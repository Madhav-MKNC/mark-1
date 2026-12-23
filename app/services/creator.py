from datetime import datetime

from app.db import (
    create_entity, create_item, find_entity_by_name, get_entity, get_item,
    get_settings, list_entities, update_item,
)
from app.services.google_cal import delete_event, is_connected, upsert_event
from app.services.llm import local_structure, structure_item
from app.services.parser import extract_datetime

ENTITY_LIST_KIND = {"priorities": "priorities", "categories": "categories", "folders": "folders"}


def resolve_entity(user_id, kind, name):
    if not name or not str(name).strip():
        return None
    clean = str(name).strip()
    existing = find_entity_by_name(user_id, kind, clean)
    if existing:
        return existing
    return create_entity(user_id, kind, clean)


def sync_calendar(user_id, item):
    settings = get_settings(user_id)
    if not is_connected(settings) or not item.get("calendarAt"):
        return item
    try:
        event_id = upsert_event(user_id, item)
        if event_id and event_id != item.get("googleEventId"):
            return update_item(user_id, item["id"], {"googleEventId": event_id})
    except Exception as exc:
        print("Calendar sync failed:", exc)
    return item


def remove_calendar(user_id, item):
    if item.get("googleEventId"):
        delete_event(user_id, item)


def _entity_names(user_id):
    return {
        "categories": [e["name"] for e in list_entities(user_id, "categories")],
        "folders": [e["name"] for e in list_entities(user_id, "folders")],
        "priorities": [e["name"] for e in list_entities(user_id, "priorities")],
    }


def _resolve_entity_name(user_id, kind, entity_id):
    if not entity_id:
        return None
    e = get_entity(user_id, kind, entity_id)
    return e["name"] if e else None


def create_structured_item(user_id, raw_text, kind="note", hints=None, source="voice"):
    hints = dict(hints or {})
    raw = str(raw_text or "").strip()
    if not raw:
        raise ValueError("No text to save")
    dt = extract_datetime(raw)
    hints["dueAt"] = hints.get("dueAt") or dt["date"]
    hints["reminderAt"] = hints.get("reminderAt") or dt["date"]
    entities = _entity_names(user_id)
    used_llm = False
    try:
        structured = structure_item(raw, kind, hints, entities, now=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"))
        used_llm = True
    except Exception as exc:
        print("OpenRouter structuring failed, using local fallback:", exc)
        structured = local_structure(raw, kind, hints)

    priority = resolve_entity(user_id, "priorities", structured.get("priority"))
    category = resolve_entity(user_id, "categories", structured.get("category"))
    folder = resolve_entity(user_id, "folders", structured.get("folder"))
    when = structured.get("dueAt") or structured.get("reminderAt")
    item = create_item(user_id, {
        "kind": structured.get("kind"),
        "title": structured.get("title"),
        "content": structured.get("content"),
        "rawText": raw,
        "tags": structured.get("tags") or [],
        "priorityId": priority["id"] if priority else None,
        "categoryId": category["id"] if category else None,
        "folderId": folder["id"] if folder else None,
        "dueAt": structured.get("dueAt") or when,
        "reminderAt": structured.get("reminderAt") or when,
        "calendarAt": when,
        "source": source,
    })
    return {"item": sync_calendar(user_id, item), "usedLLM": used_llm, "structured": structured}


def append_to_structured_item(user_id, item_id, new_raw_text, hints=None):
    hints = dict(hints or {})
    item = get_item(user_id, item_id)
    if not item:
        return create_structured_item(user_id, new_raw_text, "note", hints, source="voice")
    added = str(new_raw_text or "").strip()
    if not added:
        return {"item": item, "usedLLM": False}
    combined = (item.get("rawText") or item.get("content") or "").strip()
    combined = f"{combined}\n{added}" if combined else added
    entities = _entity_names(user_id)
    merged = {
        "title": hints.get("title") or item["title"],
        "priority": hints.get("priority") or _resolve_entity_name(user_id, "priorities", item.get("priorityId")),
        "category": hints.get("category") or _resolve_entity_name(user_id, "categories", item.get("categoryId")),
        "folder": hints.get("folder") or _resolve_entity_name(user_id, "folders", item.get("folderId")),
        "kind": item["kind"],
    }
    used_llm = False
    try:
        structured = structure_item(combined, item["kind"], merged, entities, now=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"))
        used_llm = True
    except Exception as exc:
        print("OpenRouter append structuring failed, using local fallback:", exc)
        structured = {**local_structure(combined, item["kind"], merged), "title": hints.get("title") or item["title"]}
    priority = resolve_entity(user_id, "priorities", structured.get("priority"))
    category = resolve_entity(user_id, "categories", structured.get("category"))
    folder = resolve_entity(user_id, "folders", structured.get("folder"))
    when = structured.get("dueAt") or structured.get("reminderAt") or item.get("calendarAt")
    updated = update_item(user_id, item["id"], {
        "title": structured.get("title") or item["title"],
        "content": structured.get("content"),
        "rawText": combined,
        "tags": structured.get("tags") or item.get("tags") or [],
        "priorityId": (priority["id"] if priority else None) or item.get("priorityId"),
        "categoryId": (category["id"] if category else None) or item.get("categoryId"),
        "folderId": (folder["id"] if folder else None) or item.get("folderId"),
        "dueAt": structured.get("dueAt") or item.get("dueAt") or when,
        "reminderAt": structured.get("reminderAt") or item.get("reminderAt") or when,
        "calendarAt": when,
    })
    return {"item": sync_calendar(user_id, updated), "usedLLM": used_llm, "structured": structured}
