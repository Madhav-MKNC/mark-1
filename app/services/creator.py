import threading
from datetime import datetime

from app.db import (
    create_entity, create_item, find_entity_by_name, get_entity, get_item,
    get_settings, list_entities, update_item,
)
from app.services.google_cal import delete_event, is_connected, upsert_event
from app.services.llm import local_structure, structure_item
from app.services.parser import extract_datetime


def resolve_entity(user_id, kind, name):
    if not name or not str(name).strip():
        return None
    clean = str(name).strip()
    existing = find_entity_by_name(user_id, kind, clean)
    if existing:
        return existing
    return create_entity(user_id, kind, clean)


def _calendar_sync_worker(user_id, item):
    try:
        settings = get_settings(user_id)
        if not is_connected(settings) or not item.get("calendarAt"):
            return
        event_id = upsert_event(user_id, item)
        if event_id and event_id != item.get("googleEventId"):
            update_item(user_id, item["id"], {"googleEventId": event_id})
    except Exception as exc:
        print("Calendar sync failed:", exc)


def sync_calendar(user_id, item):
    """Schedule Google Calendar sync off the request path."""
    if not item or not item.get("calendarAt"):
        return item
    threading.Thread(target=_calendar_sync_worker, args=(user_id, dict(item)), daemon=True).start()
    return item


def _calendar_delete_worker(user_id, item):
    try:
        delete_event(user_id, item)
    except Exception as exc:
        print("Calendar delete failed:", exc)


def remove_calendar(user_id, item):
    if not item or not item.get("googleEventId"):
        return
    threading.Thread(target=_calendar_delete_worker, args=(user_id, dict(item)), daemon=True).start()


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


def _now_local():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")


def _refine_created(user_id, item_id, raw, kind, hints):
    try:
        structured = structure_item(raw, kind, hints, _entity_names(user_id), now=_now_local())
        priority = resolve_entity(user_id, "priorities", structured.get("priority"))
        category = resolve_entity(user_id, "categories", structured.get("category"))
        folder = resolve_entity(user_id, "folders", structured.get("folder"))
        when = structured.get("dueAt") or structured.get("reminderAt") or hints.get("dueAt")
        patch = {
            "kind": structured.get("kind") or kind,
            "title": structured.get("title"),
            "content": structured.get("content"),
            "tags": structured.get("tags") or [],
            "dueAt": structured.get("dueAt") or hints.get("dueAt"),
            "reminderAt": structured.get("reminderAt") or hints.get("reminderAt"),
            "calendarAt": when,
        }
        if priority:
            patch["priorityId"] = priority["id"]
        if category:
            patch["categoryId"] = category["id"]
        if folder:
            patch["folderId"] = folder["id"]
        updated = update_item(user_id, item_id, patch)
        if updated and updated.get("calendarAt"):
            sync_calendar(user_id, updated)
    except Exception as exc:
        print("Background structuring failed:", exc)


def _llm_ready():
    try:
        from app.services.llm import public_openrouter_status
        return public_openrouter_status()["ready"]
    except Exception:
        return False


def create_structured_item(user_id, raw_text, kind="note", hints=None, source="voice"):
    """Save instantly with local parsing, refine with LLM in background."""
    hints = dict(hints or {})
    raw = str(raw_text or "").strip()
    if not raw:
        raise ValueError("No text to save")
    dt = extract_datetime(raw)
    hints["dueAt"] = hints.get("dueAt") or dt["date"]
    hints["reminderAt"] = hints.get("reminderAt") or dt["date"]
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
    if when:
        sync_calendar(user_id, item)
    if _llm_ready():
        threading.Thread(target=_refine_created, args=(user_id, item["id"], raw, kind, hints), daemon=True).start()
    return {"item": item, "usedLLM": False, "structured": structured}


def _refine_appended(user_id, item_id, combined, merged, item):
    try:
        structured = structure_item(combined, item["kind"], merged, _entity_names(user_id), now=_now_local())
        priority = resolve_entity(user_id, "priorities", structured.get("priority"))
        category = resolve_entity(user_id, "categories", structured.get("category"))
        folder = resolve_entity(user_id, "folders", structured.get("folder"))
        when = structured.get("dueAt") or structured.get("reminderAt") or item.get("calendarAt")
        patch = {
            "title": structured.get("title") or item["title"],
            "content": structured.get("content"),
            "rawText": combined,
            "tags": structured.get("tags") or item.get("tags") or [],
            "dueAt": structured.get("dueAt") or item.get("dueAt") or when,
            "reminderAt": structured.get("reminderAt") or item.get("reminderAt") or when,
            "calendarAt": when,
        }
        if priority:
            patch["priorityId"] = priority["id"]
        if category:
            patch["categoryId"] = category["id"]
        if folder:
            patch["folderId"] = folder["id"]
        updated = update_item(user_id, item_id, patch)
        if updated and updated.get("calendarAt"):
            sync_calendar(user_id, updated)
    except Exception as exc:
        print("Background append structuring failed:", exc)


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
    old_content = (item.get("content") or "").strip()
    content = f"{old_content}\n{added}" if old_content else added
    merged = {
        "title": hints.get("title") or item["title"],
        "priority": hints.get("priority") or _resolve_entity_name(user_id, "priorities", item.get("priorityId")),
        "category": hints.get("category") or _resolve_entity_name(user_id, "categories", item.get("categoryId")),
        "folder": hints.get("folder") or _resolve_entity_name(user_id, "folders", item.get("folderId")),
        "kind": item["kind"],
    }
    updated = update_item(user_id, item["id"], {
        "title": hints.get("title") or item["title"],
        "content": content,
        "rawText": combined,
        "priorityId": item.get("priorityId"),
        "categoryId": item.get("categoryId"),
        "folderId": item.get("folderId"),
        "dueAt": item.get("dueAt"),
        "reminderAt": item.get("reminderAt"),
        "calendarAt": item.get("calendarAt"),
    })
    if _llm_ready():
        threading.Thread(target=_refine_appended, args=(user_id, item["id"], combined, merged, dict(item)), daemon=True).start()
    return {"item": updated, "usedLLM": False}
