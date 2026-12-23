import json
import re
import secrets
from datetime import datetime, timezone

from app.db import find_entity_by_name, create_entity, get_item
from app.services.creator import create_structured_item, append_to_structured_item
from app.services.assistant import run_assistant
from app.services.parser import parse_command

SESSIONS = {}

SAVE_TRIGGERS = [
    r"\b(?:save|store)\s+(?:this|that|it|all\s+of\s+this|everything(?:\s+so\s+far)?)\b",
    r"\b(?:save|store)\s+(?:the\s+|my\s+|all\s+(?:the\s+)?)?(?:final\s+)?(?:thing|stuff|text|content|draft|dictation|transcript|summary|notes?|todo|task)\b",
    r"\b(?:save|store)\s+(?:this\s+|the\s+)?note\b",
    r"\b(?:save|store)\s+(?:this|it)\s+(?:as|for|to|into|under)\b",
    r"\b(?:save|store)\b[^.!?]{0,70}\b(?:as|for|into|under|to)\b[^.!?]{0,70}\b(?:note|todo|task|item)\b",
    r"\b(?:make|create)\s+(?:a\s+)?note\s+(?:of|from)\s+(?:this|that|it)\b",
    r"\bnote\s+banao\b",
    r"\bnote\s+(?:bana|save)\s*(?:do|karo|kro)?\b",
    r"\b(?:isko|ise|is\s+ko|is\s+note\s+ko|ye|yeh)\s+(?:save|store)\s*(?:kar[oa]?|kro|do)?\b",
    r"\b(?:save|store)\s*(?:kar[oa]?|kro)\b",
    r"\b(?:yaad\s+rakh(?:o|na)|likh\s+(?:do|lo))\b",
    r"\b(?:save\s+this\s+as|save\s+it\s+as)\b",
    r"\b(?:save\s+this\s+too|add\s+this\s+too|append\s+this)\b",
]
APPEND_TRIGGERS = [
    r"\b(?:add|append)\s+(?:this|it|that)\s+(?:too|also)\b",
    r"\b(?:add|append)\s+(?:this|it|that)\s+to\s+(?:the\s+)?(?:same|last|previous)\s+(?:note|item)\b",
    r"\b(?:add\s+more\s+to|append\s+to)\s+(?:the\s+)?(?:same|last|previous)\s+(?:note|item)\b",
]
DIRECT_PATTERNS = [
    r"\b(?:add|create|make|new|banao|bana\s+do)\s+(?:a\s+|an\s+|new\s+|ek\s+)?(?:todo|task|reminder)\b",
    r"\b(?:add|create|make|new)\s+(?:a\s+|an\s+)?(?:folder|category|priority|tag|label)\b",
    r"\b(?:remind\s+me|set\s+(?:a\s+)?reminder|yaad\s+dilana)\b",
    r"\b(?:delete|remove|हटाओ)\s+(?:the\s+|my\s+)?(?:\w+\s+){0,6}(?:todo|task|note|item|folder|category|priority|\w+)",
    r"\b(?:complete|finish|mark)\b",
    r"\b(?:move|put)\b.*\b(?:folder|category|priority)\b",
    r"\b(?:add|create|new|write|save)\s+(?:a\s+|an\s+)?note\b",
    r"\b(?:show|open|go\s+to)\b",
]
STOP_NAMES = {"a", "an", "the", "this", "my", "new", "it", "that", "for", "as", "to", "note", "todo", "task", "item", "same", "last", "previous"}


def _join(a, b):
    a = (a or "").rstrip()
    b = (b or "").lstrip()
    return b if not a else a if not b else f"{a} {b}"


def _boundary(text, idx):
    before = text[:idx].rstrip()
    if not before:
        return True
    if before[-1] in ".!?;:,\n":
        return True
    return bool(re.search(r"\b(?:and\s+then|then|and\s+also|also|and)$", before, re.I))


def _find_trigger(text):
    best = None
    for rex in SAVE_TRIGGERS:
        m = re.search(rex, text, re.I)
        if m and (not best or m.start() < best["index"]):
            best = {"index": m.start(), "type": "save"}
    for rex in APPEND_TRIGGERS:
        m = re.search(rex, text, re.I)
        if m and (not best or m.start() < best["index"]):
            best = {"index": m.start(), "type": "append"}
    for rex in DIRECT_PATTERNS:
        for m in re.finditer(rex, text, re.I):
            if _boundary(text, m.start()):
                if not best or m.start() < best["index"]:
                    best = {"index": m.start(), "type": "direct"}
                break
    return best


def _command_end(text, start):
    for i in range(start, len(text)):
        ch = text[i]
        if ch in ".!?":
            if ch == "." and i > 0 and i + 1 < len(text) and text[i - 1].isdigit() and text[i + 1].isdigit():
                continue
            return i + 1
        if ch == "\n":
            return i + 1
    return len(text)


def _clean_name(v):
    v = re.sub(r"\b(?:please|karo|kar\s+do|do|kro)\b", " ", v, flags=re.I)
    return re.sub(r"\s+", " ", v).strip(" \"'-")


def _parse_save(cmd):
    hints = {}
    is_todo = bool(re.search(r"\b(?:todo|task)\b", cmd, re.I)) and not re.search(r"\bnote\b", cmd, re.I)
    hints["kind"] = "todo" if is_todo else "note"

    m = (re.search(r"\b(?:for|as|to|into|under|titled|called|named)\s+(?:this\s+|my\s+|the\s+)?([^,.!?\"\n]+?)\s+(?:note|todo|task|item)\b", cmd, re.I)
         or re.search(r"\b(?:note|todo|task)\s+(?:titled|called|named)\s+([^,.!?\"\n]+)", cmd, re.I)
         or re.search(r"\b(?:titled|called|named)\s+([^,.!?\"\n]+)", cmd, re.I)
         or re.search(r"\b(?:for|save\s+as)\s+(?:this\s+|my\s+|the\s+)?([^,.!?\"\n]+?)(?=\s+with\b|\s+and\b|\s+priority\b|\s+category\b|\s+folder\b|$)", cmd, re.I))
    if m:
        name = _clean_name(m.group(1))
        if name and name.lower() not in STOP_NAMES and not re.search(r"\b(?:priority|category|folder|tags?)\b", name, re.I):
            hints["title"] = name

    m = (re.search(r"\b(?:with\s+)?priority\s*(?:is|to|as|=|:)?\s*[\"']?([\w-]+)", cmd, re.I)
         or re.search(r"\bwith\s+[\"']?([\w-]+)[\"']?\s+priority\b", cmd, re.I))
    if m and m.group(1).lower() not in ("is", "to", "as", "set", "karo", "do"):
        hints["priority"] = _clean_name(m.group(1))

    m = (re.search(r"\b(?:with\s+)?category\s*(?:is|to|as|=|:)?\s*[\"']?([\w -]+?)(?=\s+(?:folder|priority|tags?|and|with)\b|[,.]|$)", cmd, re.I)
         or re.search(r"\bin\s+[\"']?([\w -]+?)[\"']?\s+category\b", cmd, re.I))
    if m:
        hints["category"] = _clean_name(m.group(1))

    m = (re.search(r"\b(?:with\s+)?folder\s*(?:is|to|as|=|:)?\s*[\"']?([\w -]+?)(?=\s+(?:category|priority|tags?|and|with)\b|[,.]|$)", cmd, re.I)
         or re.search(r"\bin\s+[\"']?([\w -]+?)[\"']?\s+folder\b", cmd, re.I))
    if m:
        hints["folder"] = _clean_name(m.group(1))

    m = re.search(r"\btags?\s*(?:are|as|=|:)?\s*([^.!?]+?)(?=\s+(?:priority|category|folder|with)\b|$)", cmd, re.I)
    if m:
        tags = [_clean_name(t).lower() for t in re.split(r"\s*(?:,|and|&)\s*", m.group(1), flags=re.I)]
        tags = [t for t in tags if t and len(t) < 30]
        if tags:
            hints["tags"] = tags[:6]
    return hints


def create_session(user_id):
    sid = "vs-" + secrets.token_hex(6)
    SESSIONS[sid] = {
        "id": sid, "userId": user_id, "transcript": "", "pending": "", "lastItemId": None,
        "llmHistory": [], "messages": [], "events": [],
    }
    return snapshot(SESSIONS[sid])


def snapshot(s):
    return {
        "sessionId": s["id"], "transcript": s["transcript"], "pending": s["pending"],
        "messages": s["messages"], "events": s["events"],
        "itemsCreated": [e["itemId"] for e in s["events"] if e.get("itemId")],
    }


def get_session(sid, user_id):
    s = SESSIONS.get(sid)
    if not s or s["userId"] != user_id:
        return None
    return s


def _msg(s, text):
    s["messages"].append({"text": text, "at": datetime.now(timezone.utc).isoformat()})


def _ev(s, ev):
    ev["at"] = datetime.now(timezone.utc).isoformat()
    s["events"].append(ev)


def _find_by_title(user_id, title):
    needle = (title or "").strip().lower()
    if not needle:
        return None
    from app.db import list_items
    items = list_items(user_id)
    for i in items:
        if i["title"].lower() == needle:
            return i
    for i in items:
        if needle in i["title"].lower():
            return i
    return None


def _handle_save(user_id, s, cmd, append_mode):
    hints = _parse_save(cmd)
    pending = s["pending"].strip()
    target = None
    if hints.get("title"):
        target = _find_by_title(user_id, hints["title"])
    if not target and append_mode and s["lastItemId"]:
        target = get_item(user_id, s["lastItemId"])
    if not target and s["lastItemId"] and re.search(r"\b(?:too|also|same\s+note|append|add\s+to)\b", cmd, re.I):
        target = get_item(user_id, s["lastItemId"])
    if s["lastItemId"] and re.search(r"\b(?:same|last|previous)\s+(?:note|item)\b", cmd, re.I):
        target = get_item(user_id, s["lastItemId"]) or target

    if not pending:
        _msg(s, f'Nothing new to add to "{target["title"]}".' if target else "Nothing new to save yet.")
        return

    try:
        if target:
            result = append_to_structured_item(user_id, target["id"], pending, {**hints, "title": target["title"]})
            item = result["item"]
            s["lastItemId"] = item["id"]
            _ev(s, {"type": "item_updated", "itemId": item["id"], "title": item["title"], "item": item})
            _msg(s, f'Added to "{item["title"]}".')
        else:
            result = create_structured_item(user_id, pending, hints.get("kind") or "note", hints, source="voice")
            item = result["item"]
            s["lastItemId"] = item["id"]
            _ev(s, {"type": "item_created", "itemId": item["id"], "title": item["title"], "item": item})
            _msg(s, f'Saved "{item["title"]}".')
        s["pending"] = ""
    except Exception as exc:
        _msg(s, f"Could not save: {exc}")


def _handle_direct(user_id, s, cmd):
    try:
        result = run_assistant(user_id, cmd, s["llmHistory"])
        if result.get("llmMessages"):
            s["llmHistory"] = result["llmMessages"]
        if result.get("reply"):
            _msg(s, result["reply"])
        for action in result.get("actions") or []:
            item = action.get("item") or {}
            if item.get("id") or action.get("id"):
                if action.get("type") in ("create", "create_item") and item.get("id"):
                    if not item.get("rawText") or item.get("rawText") == item.get("title"):
                        from app.db import update_item
                        patched = update_item(user_id, item["id"], {"rawText": cmd})
                        if patched:
                            item = patched
                            action["item"] = item
                _ev(s, {"type": action.get("type") or "action", "itemId": item.get("id") or action.get("id"), "title": item.get("title") or action.get("title") or "", "item": item})
        if result.get("navigate"):
            _ev(s, {"type": "navigate", **result["navigate"]})
    except Exception as exc:
        _msg(s, f"Command failed: {exc}")


def append_text(user_id, sid, text):
    s = get_session(sid, user_id)
    if not s:
        return None
    text = str(text or "").strip()
    if text:
        s["transcript"] = _join(s["transcript"], text)
        remaining = text
        guard = 0
        while remaining.strip() and guard < 25:
            guard += 1
            hit = _find_trigger(remaining)
            if not hit:
                s["pending"] = _join(s["pending"], remaining)
                break
            before = remaining[:hit["index"]]
            if before.strip():
                s["pending"] = _join(s["pending"], before)
            end = _command_end(remaining, hit["index"])
            cmd = remaining[hit["index"]:end].strip()
            remaining = remaining[end:]
            if hit["type"] == "save":
                _handle_save(user_id, s, cmd, False)
            elif hit["type"] == "append":
                _handle_save(user_id, s, cmd, True)
            else:
                _handle_direct(user_id, s, cmd)
    return snapshot(s)


def finish(user_id, sid):
    s = get_session(sid, user_id)
    if not s:
        return None
    if s["pending"].strip():
        _handle_save(user_id, s, "save this as note", False)
    s["pending"] = ""
    snap = snapshot(s)
    SESSIONS.pop(sid, None)
    return snap
