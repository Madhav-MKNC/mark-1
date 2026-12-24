import json
from datetime import datetime, timezone

from app import db
from app.services.creator import create_structured_item, sync_calendar, remove_calendar
from app.services.llm import chat_tools
from app.services.parser import parse_command, extract_datetime, extract_entities

ENTITY_LABEL = {"folders": "folder", "categories": "category", "priorities": "priority"}


def fmt_item(user_id, item):
    priority = db.get_entity(user_id, "priorities", item.get("priorityId")) if item.get("priorityId") else None
    category = db.get_entity(user_id, "categories", item.get("categoryId")) if item.get("categoryId") else None
    folder = db.get_entity(user_id, "folders", item.get("folderId")) if item.get("folderId") else None
    return {**item, "priority": priority, "category": category, "folder": folder}


def _find_by_query(user_id, query):
    q = (query or "").strip().lower()
    if not q:
        return None
    items = db.list_items(user_id)
    for i in items:
        if i["title"].lower() == q:
            return i
    for i in items:
        if q in i["title"].lower():
            return i
    return None


def run_local(user_id, text):
    cmd = parse_command(text)
    intent = cmd.get("intent")

    def reply(message, actions=None, navigate=None):
        return {"reply": message, "actions": actions or [], "navigate": navigate}

    if intent == "noop":
        return {**reply("I did not catch that."), "_unmatched": True}
    if intent == "help":
        return reply('Voice or text: "Add todo call mom tomorrow at 5", "Note: meeting ideas", "Create category Finance", "Complete call mom", "Show reminders", "Empty bin".')
    if intent == "navigate":
        return reply("", [], {"view": cmd["view"], "query": cmd.get("query", "")})
    if intent == "search":
        return reply("", [], {"view": "search", "query": cmd.get("query", "")})
    if intent == "empty_bin":
        removed = db.purge_all_bin(user_id)
        for item in removed:
            remove_calendar(user_id, item)
        return reply(f"Emptied bin ({len(removed)} items).", [{"type": "purge_bin", "count": len(removed)}])
    if intent == "restore":
        target = _find_by_query(user_id, cmd.get("query")) or (db.list_bin(user_id) or [None])[0]
        if not target:
            return reply("Nothing in the bin to restore.")
        db.restore_item(user_id, target["id"])
        return reply(f'Restored "{target["title"]}".', [{"type": "restore", "id": target["id"], "title": target["title"]}])
    if intent == "create_entity":
        label = ENTITY_LABEL[cmd["entityKind"]]
        if db.find_entity_by_name(user_id, cmd["entityKind"], cmd["name"]):
            return reply(f"That {label} already exists.")
        entity = db.create_entity(user_id, cmd["entityKind"], cmd["name"])
        return reply(f'Created {label} "{entity["name"]}".', [{"type": "create_entity", "entityKind": cmd["entityKind"], "entity": entity}])
    if intent == "delete_entity":
        label = ENTITY_LABEL[cmd["entityKind"]]
        entity = db.find_entity_by_name(user_id, cmd["entityKind"], cmd["name"])
        if not entity:
            return reply(f'I could not find a {label} named "{cmd["name"]}".')
        db.delete_entity(user_id, cmd["entityKind"], entity["id"])
        return reply(f'Deleted {label} "{entity["name"]}".', [{"type": "delete_entity", "entityKind": cmd["entityKind"], "id": entity["id"]}])
    if intent == "complete_item":
        if cmd.get("query"):
            item = _find_by_query(user_id, cmd["query"])
        else:
            open_todos = [i for i in db.list_items(user_id) if i["kind"] == "todo" and not i["completed"]]
            item = open_todos[0] if open_todos else None
        if not item:
            return reply(f'I could not find "{cmd["query"]}".' if cmd.get("query") else "No open todos.")
        db.update_item(user_id, item["id"], {"completed": True})
        return reply(f'Done: "{item["title"]}".', [{"type": "complete", "id": item["id"], "title": item["title"]}])
    if intent == "create":
        body_text = cmd.get("body") or cmd.get("raw")
        dt = extract_datetime(body_text)
        matched = extract_entities(body_text, {
            "priorities": db.list_entities(user_id, "priorities"),
            "categories": db.list_entities(user_id, "categories"),
            "folders": db.list_entities(user_id, "folders"),
        })
        prio = db.get_entity(user_id, "priorities", matched["priorityId"]) if matched["priorityId"] else None
        cat = db.get_entity(user_id, "categories", matched["categoryId"]) if matched["categoryId"] else None
        fold = db.get_entity(user_id, "folders", matched["folderId"]) if matched["folderId"] else None
        result = create_structured_item(user_id, body_text, cmd.get("kind") or "todo", {
            "kind": cmd.get("kind") or "todo",
            "priority": prio["name"] if prio else None,
            "category": cat["name"] if cat else None,
            "folder": fold["name"] if fold else None,
            "dueAt": dt["date"], "reminderAt": dt["date"],
            "suggestedTitle": cmd.get("title"),
        }, source="text")
        item = result["item"]
        when = f' for {dt["label"] or item["dueAt"]}' if item.get("dueAt") else ""
        what = "Note" if item["kind"] == "note" else "Todo"
        return reply(f'{what} created: "{item["title"]}"{when}.', [{"type": "create", "item": fmt_item(user_id, item)}], {"view": "vault"})
    return {**reply("Not sure what to do."), "_unmatched": True}


TOOL_DEFS = [
    {
        "type": "function",
        "function": {
            "name": "create_item",
            "description": "Create a todo or note. Put cleaned structured text in content, preserve the verbatim spoken input in raw_text, add 1-4 tags, and use due_at/reminder_at ISO strings when a time is mentioned.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["todo", "note"]},
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                    "raw_text": {"type": "string", "description": "Exact raw user input/transcript"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "priority": {"type": "string"},
                    "category": {"type": "string"},
                    "folder": {"type": "string"},
                    "due_at": {"type": "string"},
                    "reminder_at": {"type": "string"},
                },
                "required": ["kind", "title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_item",
            "description": "Update fields of an existing item found by title.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"}, "title": {"type": "string"}, "content": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}}, "priority": {"type": "string"},
                    "category": {"type": "string"}, "folder": {"type": "string"},
                    "due_at": {"type": "string"}, "reminder_at": {"type": "string"}, "completed": {"type": "boolean"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_item",
            "description": "Move an item to the bin by title.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_entity",
            "description": "Create a folder, category, or priority.",
            "parameters": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["folders", "categories", "priorities"]}, "name": {"type": "string"}}, "required": ["kind", "name"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_items",
            "description": "List active items, optionally filtered.",
            "parameters": {"type": "object", "properties": {"kind": {"type": "string", "enum": ["todo", "note"]}, "completed": {"type": "boolean"}, "category": {"type": "string"}, "priority": {"type": "string"}}},
        },
    },
    {"type": "function", "function": {"name": "empty_bin", "description": "Permanently empty the bin.", "parameters": {"type": "object", "properties": {}}}},
    {
        "type": "function",
        "function": {
            "name": "navigate",
            "description": "Open a view in the app.",
            "parameters": {"type": "object", "properties": {"view": {"type": "string", "enum": ["home", "vault", "calendar", "bin", "settings", "search"]}, "query": {"type": "string"}}, "required": ["view"]},
        },
    },
]


def _ensure_entity(user_id, kind, name):
    if not name:
        return None
    existing = db.find_entity_by_name(user_id, kind, name)
    return existing or db.create_entity(user_id, kind, name)


def run_tool(user_id, name, args):
    if name == "create_item":
        priority = _ensure_entity(user_id, "priorities", args.get("priority"))
        category = _ensure_entity(user_id, "categories", args.get("category"))
        folder = _ensure_entity(user_id, "folders", args.get("folder"))
        when = args.get("due_at") or args.get("reminder_at")
        item = db.create_item(user_id, {
            "kind": args.get("kind"), "title": args.get("title"), "content": args.get("content") or "",
            "rawText": args.get("raw_text") or args.get("content") or args.get("title"),
            "tags": args.get("tags") if isinstance(args.get("tags"), list) else [], "source": "assistant",
            "priorityId": priority["id"] if priority else None, "categoryId": category["id"] if category else None,
            "folderId": folder["id"] if folder else None, "dueAt": args.get("due_at") or when,
            "reminderAt": args.get("reminder_at") or when, "calendarAt": when,
        })
        item = sync_calendar(user_id, item)
        return {"item": fmt_item(user_id, item)}
    if name == "update_item":
        item = _find_by_query(user_id, args.get("query"))
        if not item:
            return {"error": f'No item matching "{args.get("query")}"'}
        patch = {}
        if args.get("title"):
            patch["title"] = args["title"]
        if "content" in args:
            patch["content"] = args["content"]
        if isinstance(args.get("tags"), list):
            patch["tags"] = args["tags"]
        if "completed" in args:
            patch["completed"] = args["completed"]
        if "priority" in args:
            e = _ensure_entity(user_id, "priorities", args["priority"])
            patch["priorityId"] = e["id"] if e else None
        if "category" in args:
            e = _ensure_entity(user_id, "categories", args["category"])
            patch["categoryId"] = e["id"] if e else None
        if "folder" in args:
            e = _ensure_entity(user_id, "folders", args["folder"])
            patch["folderId"] = e["id"] if e else None
        if "due_at" in args:
            patch["dueAt"] = args["due_at"]
            patch["calendarAt"] = args["due_at"]
        if "reminder_at" in args:
            patch["reminderAt"] = args["reminder_at"]
        updated = db.update_item(user_id, item["id"], patch)
        sync_calendar(user_id, updated)
        return {"item": fmt_item(user_id, updated)}
    if name == "delete_item":
        item = _find_by_query(user_id, args.get("query"))
        if not item:
            return {"error": f'No item matching "{args.get("query")}"'}
        remove_calendar(user_id, item)
        db.soft_delete_item(user_id, item["id"])
        return {"deleted": item["title"]}
    if name == "create_entity":
        entity = _ensure_entity(user_id, args.get("kind"), args.get("name"))
        return {"entity": entity, "entityKind": args.get("kind")}
    if name == "list_items":
        items = db.list_items(user_id)
        if args.get("kind"):
            items = [i for i in items if i["kind"] == args["kind"]]
        if "completed" in args:
            items = [i for i in items if i["completed"] == bool(args["completed"])]
        if args.get("category"):
            cat = db.find_entity_by_name(user_id, "categories", args["category"])
            items = [i for i in items if i.get("categoryId") == (cat["id"] if cat else None)]
        if args.get("priority"):
            pr = db.find_entity_by_name(user_id, "priorities", args["priority"])
            items = [i for i in items if i.get("priorityId") == (pr["id"] if pr else None)]
        return {"items": [fmt_item(user_id, i) for i in items[:50]]}
    if name == "empty_bin":
        return {"removed": len(db.purge_all_bin(user_id))}
    if name == "navigate":
        return {"view": args.get("view"), "query": args.get("query", "")}
    return {"error": f"Unknown tool {name}"}


SYSTEM_PROMPT = """You are Clera, a concise personal assistant inside a notes/todos app.
Current local time: %NOW% (%NOW_LOCAL%).
Existing categories: %CATEGORIES%.
Existing priorities: %PRIORITIES%.
Existing folders: %FOLDERS%.
Use tools to perform all changes. Always infer a clean short title, 1-4 lowercase tags, priority, category, folder, and date/time from the user's message (English, Hindi, or Hinglish). Clean up speech disfluencies into well-structured markdown content while preserving every fact. Always put the exact raw utterance in raw_text. When the user mentions any time, set due_at/reminder_at as ISO 8601 so a calendar event gets created. Do not ask for confirmation. Reply in one short sentence after using tools."""


def run_assistant(user_id, text, llm_history=None):
    local = run_local(user_id, text)
    if not local.get("_unmatched"):
        local.pop("_unmatched", None)
        return local
    local.pop("_unmatched", None)
    from app.services.llm import public_openrouter_status
    status = public_openrouter_status()
    if not status["ready"]:
        return local

    settings = db.get_settings(user_id)
    system = (SYSTEM_PROMPT
              .replace("%NOW%", datetime.now(timezone.utc).isoformat())
              .replace("%NOW_LOCAL%", datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"))
              .replace("%CATEGORIES%", ", ".join(e["name"] for e in db.list_entities(user_id, "categories")) or "none")
              .replace("%PRIORITIES%", ", ".join(e["name"] for e in db.list_entities(user_id, "priorities")) or "none")
              .replace("%FOLDERS%", ", ".join(e["name"] for e in db.list_entities(user_id, "folders")) or "none"))
    history = (llm_history or [])[-12:]
    messages = [{"role": "system", "content": system}, *history, {"role": "user", "content": text}]
    actions, navigate, reply_text = [], None, ""
    try:
        for _ in range(6):
            data = chat_tools(messages, TOOL_DEFS, {"temperature": 0.2, "maxTokens": 2000})
            msg = data["choices"][0]["message"]
            messages.append(msg)
            if msg.get("content"):
                reply_text = msg["content"]
            calls = msg.get("tool_calls") or []
            if not calls:
                break
            for call in calls:
                try:
                    args = json.loads(call["function"].get("arguments") or "{}")
                except Exception:
                    args = {}
                result = run_tool(user_id, call["function"]["name"], args)
                if call["function"]["name"] == "navigate":
                    navigate = {"view": result.get("view"), "query": result.get("query", "")}
                else:
                    actions.append({"type": call["function"]["name"], **result})
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
        return {"reply": reply_text or "Done.", "actions": actions, "navigate": navigate, "llmMessages": messages[1:]}
    except Exception as exc:
        print("LLM assistant failed, falling back to local:", exc)
        return {**local, "fallback": True}
