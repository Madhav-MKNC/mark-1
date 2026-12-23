import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, jsonify, redirect, request

from app import db
from app.config import Config
from app.services import google_cal as google
from app.services.assistant import run_assistant
from app.services.creator import remove_calendar, sync_calendar
from app.services.llm import public_openrouter_status, public_stt_status, transcribe_audio
from app.services.voice import append_text, create_session, finish

api = Blueprint("api", __name__)

ENTITY_KINDS = {"folders", "categories", "priorities"}
ALLOWED_APPEARANCE = {"mode", "accent", "surface", "background", "customBg", "density", "radius", "font"}


def _user_id():
    token = request.cookies.get("clera_session")
    return db.get_user_by_token(token) if token else None


def require_auth(fn):
    def wrapper(*args, **kwargs):
        user = _user_id()
        if not user:
            return jsonify({"error": "Not signed in"}), 401
        return fn(user, *args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper


def _decorate(item, entities):
    lookup = {}
    for kind, entries in entities.items():
        for e in entries:
            lookup[f"{kind}:{e['id']}"] = e
    return {
        **item,
        "priority": lookup.get(f"priorities:{item.get('priorityId')}"),
        "category": lookup.get(f"categories:{item.get('categoryId')}"),
        "folder": lookup.get(f"folders:{item.get('folderId')}"),
    }


def _entity_map(user_id):
    return db.list_entities_all(user_id)


# ---------- auth ----------

@api.get("/api/auth/me")
def auth_me():
    return jsonify({"user": _user_id()})


@api.get("/api/auth/google")
def auth_google():
    if not google.configured():
        return jsonify({"error": "Google sign-in is not configured"}), 503
    state = google.make_state({"redirectUri": google.login_redirect_uri(request), "returnTo": google.base_origin(request), "type": "login"})
    return redirect(google.login_auth_url(state, google.login_redirect_uri(request)))


@api.get("/api/auth/google/callback")
def auth_callback():
    try:
        state = google.read_state(request.args.get("state"))
        code = request.args.get("code")
        if not state or state.get("type") != "login" or not code:
            raise RuntimeError("Invalid or expired sign-in state")
        user = google.exchange_login_code(code, state["redirectUri"])
        token = db.create_auth_session(user["id"])
        resp = redirect(state.get("returnTo", "") + "/")
        resp.set_cookie(
            Config.SESSION_COOKIE, token, max_age=Config.SESSION_MAX_AGE,
            httponly=True, samesite="Lax", secure=request.is_secure,
        )
        return resp
    except Exception as exc:
        print("Google login failed:", exc)
        return f'<h3>Sign-in failed</h3><p>{exc}</p><p><a href="{google.base_origin(request)}/">Back to Clera</a></p>', 500


@api.post("/api/auth/logout")
def auth_logout():
    db.delete_auth_session(request.cookies.get(Config.SESSION_COOKIE))
    resp = jsonify({"ok": True})
    resp.delete_cookie(Config.SESSION_COOKIE)
    return resp


# ---------- bootstrap ----------

@api.get("/api/bootstrap")
@require_auth
def bootstrap(user):
    uid = user["id"]
    items, bin_items = db.list_all(uid)
    entities = _entity_map(uid)
    settings = db.get_settings(uid)
    tokens = (settings.get("google") or {}).get("tokens") or {}
    return jsonify({
        "user": user,
        "items": [_decorate(i, entities) for i in items],
        "bin": [_decorate(i, entities) for i in bin_items],
        "folders": entities["folders"],
        "categories": entities["categories"],
        "priorities": entities["priorities"],
        "settings": db.public_settings(settings),
        "llmReady": public_openrouter_status()["ready"],
        "google": {
            "configured": google.calendar_configured(),
            "connected": bool(tokens.get("refresh_token") or tokens.get("access_token")),
            "email": (settings.get("google") or {}).get("calendarEmail", ""),
        },
        "serverTime": db.now_iso(),
    })


# ---------- items ----------

@api.post("/api/items")
@require_auth
def create_item(user):
    uid = user["id"]
    b = request.get_json(silent=True) or {}
    if not b.get("title") or not str(b.get("title")).strip():
        return jsonify({"error": "title required"}), 400
    when = b.get("calendarAt") or b.get("dueAt") or b.get("reminderAt")
    item = db.create_item(uid, {**b, "title": str(b["title"]), "calendarAt": b.get("calendarAt") if b.get("calendarAt") is not None else when})
    item = sync_calendar(uid, item)
    return jsonify(_decorate(item, _entity_map(uid)))


@api.patch("/api/items/<item_id>")
@require_auth
def patch_item(user, item_id):
    uid = user["id"]
    existing = db.get_item(uid, item_id)
    if not existing:
        return jsonify({"error": "not found"}), 404
    patch = dict(request.get_json(silent=True) or {})
    if "dueAt" in patch and "calendarAt" not in patch:
        patch["calendarAt"] = patch["dueAt"]
    if patch.get("calendarAt") is None and existing.get("googleEventId"):
        remove_calendar(uid, existing)
        patch["googleEventId"] = None
    item = db.update_item(uid, item_id, patch)
    if not item:
        return jsonify({"error": "not found"}), 404
    item = sync_calendar(uid, item)
    return jsonify(_decorate(item, _entity_map(uid)))


@api.delete("/api/items/<item_id>")
@require_auth
def delete_item(user, item_id):
    uid = user["id"]
    item = db.get_item(uid, item_id)
    if not item:
        return jsonify({"error": "not found"}), 404
    remove_calendar(uid, item)
    removed = db.soft_delete_item(uid, item_id)
    return jsonify(removed)


@api.post("/api/items/<item_id>/restore")
@require_auth
def restore_item(user, item_id):
    uid = user["id"]
    restored = db.restore_item(uid, item_id)
    if not restored:
        return jsonify({"error": "not found"}), 404
    return jsonify(sync_calendar(uid, restored))


@api.post("/api/bin/purge")
@require_auth
def purge_bin(user):
    uid = user["id"]
    ids = (request.get_json(silent=True) or {}).get("ids") or []
    removed = db.purge_items(uid, ids)
    for item in removed:
        remove_calendar(uid, item)
    return jsonify({"ok": True, "purged": len(removed)})


@api.post("/api/bin/empty")
@require_auth
def empty_bin(user):
    uid = user["id"]
    removed = db.purge_all_bin(uid)
    for item in removed:
        remove_calendar(uid, item)
    return jsonify({"ok": True, "purged": len(removed)})


# ---------- entities ----------

@api.post("/api/entities/<kind>")
@require_auth
def create_entity(user, kind):
    if kind not in ENTITY_KINDS:
        return jsonify({"error": "bad kind"}), 400
    body = request.get_json(silent=True) or {}
    name = str(body.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name required"}), 400
    if db.find_entity_by_name(user["id"], kind, name):
        return jsonify({"error": "already exists"}), 409
    return jsonify(db.create_entity(user["id"], kind, name, body.get("color")))


@api.patch("/api/entities/<kind>/<entity_id>")
@require_auth
def patch_entity(user, kind, entity_id):
    if kind not in ENTITY_KINDS:
        return jsonify({"error": "bad kind"}), 400
    updated = db.update_entity(user["id"], kind, entity_id, request.get_json(silent=True) or {})
    if not updated:
        return jsonify({"error": "not found"}), 404
    return jsonify(updated)


@api.delete("/api/entities/<kind>/<entity_id>")
@require_auth
def delete_entity(user, kind, entity_id):
    if kind not in ENTITY_KINDS:
        return jsonify({"error": "bad kind"}), 400
    removed = db.delete_entity(user["id"], kind, entity_id)
    if not removed:
        return jsonify({"error": "not found"}), 404
    return jsonify({"ok": True})


# ---------- settings ----------

@api.get("/api/settings")
@require_auth
def get_settings(user):
    return jsonify(db.get_public_settings(user["id"]))


@api.patch("/api/settings")
@require_auth
def patch_settings(user):
    body = dict(request.get_json(silent=True) or {})
    if isinstance(body.get("appearance"), dict):
        body["appearance"] = {k: v for k, v in body["appearance"].items() if k in ALLOWED_APPEARANCE}
    return jsonify(db.update_settings(user["id"], body))


# ---------- assistant ----------

@api.post("/api/assistant")
@require_auth
def assistant(user):
    body = request.get_json(silent=True) or {}
    text = body.get("text")
    if not text or not str(text).strip():
        return jsonify({"error": "text required"}), 400
    return jsonify(run_assistant(user["id"], str(text), body.get("history")))


@api.post("/api/transcribe")
@require_auth
def transcribe(user):
    body = request.get_json(silent=True) or {}
    audio = body.get("audio")
    if not audio or not isinstance(audio, str):
        return jsonify({"error": "audio required"}), 400
    try:
        return jsonify({"text": transcribe_audio(audio, body.get("lang") or "auto")})
    except Exception as exc:
        code = 503 if "No speech-to-text provider" in str(exc) else 502
        return jsonify({"error": str(exc)}), code


# ---------- voice sessions ----------

@api.post("/api/voice/session")
@require_auth
def voice_session(user):
    return jsonify(create_session(user["id"]))


@api.post("/api/voice/session/<session_id>/text")
@require_auth
def voice_text(user, session_id):
    body = request.get_json(silent=True) or {}
    text = body.get("text")
    if not isinstance(text, str):
        return jsonify({"error": "text required"}), 400
    snap = append_text(user["id"], session_id, text)
    if not snap:
        return jsonify({"error": "session not found"}), 404
    return jsonify(snap)


@api.post("/api/voice/session/<session_id>/finish")
@require_auth
def voice_finish(user, session_id):
    snap = finish(user["id"], session_id)
    if not snap:
        return jsonify({"error": "session not found"}), 404
    return jsonify(snap)


# ---------- google calendar ----------

@api.get("/api/google/status")
@require_auth
def google_status(user):
    settings = db.get_settings(user["id"])
    tokens = (settings.get("google") or {}).get("tokens") or {}
    return jsonify({
        "configured": google.calendar_configured(),
        "connected": bool(tokens.get("refresh_token") or tokens.get("access_token")),
        "email": (settings.get("google") or {}).get("calendarEmail", ""),
    })


@api.get("/api/google/auth")
@require_auth
def google_auth(user):
    if not google.calendar_configured():
        return jsonify({"error": "Google OAuth not configured in .env"}), 400
    redirect_uri = google.calendar_redirect_uri(request)
    state = google.make_state({"redirectUri": redirect_uri, "userId": user["id"], "type": "calendar"})
    return redirect(google.calendar_auth_url(state, redirect_uri))


@api.get("/api/google/callback")
def google_callback():
    try:
        state = google.read_state(request.args.get("state"))
        code = request.args.get("code")
        if not code or not state or state.get("type") != "calendar":
            raise RuntimeError("Invalid or expired Google state")
        google.exchange_calendar_code(state["userId"], code, state.get("redirectUri") or google.calendar_redirect_uri(request))
        result = google.sync_all(state["userId"])
        return f'''<!doctype html><html><body style="font-family:system-ui;background:#08090b;color:#f4f1ea;padding:32px">
          <h3>Google Calendar connected</h3>
          <p>Synced {result['synced']}/{result['total']} scheduled items.</p>
          <script>
            try {{ if (window.opener) {{ window.opener.location.reload(); window.close(); }} else {{ setTimeout(() => location.href = '/?google=connected', 900); }} }} catch (e) {{ location.href = '/?google=connected'; }}
          </script></body></html>'''
    except Exception as exc:
        return f"Google connection failed: {exc}", 500


@api.post("/api/google/sync")
@require_auth
def google_sync(user):
    settings = db.get_settings(user["id"])
    if not google.is_connected(settings):
        return jsonify({"error": "Google Calendar not connected"}), 400
    return jsonify(google.sync_all(user["id"]))


@api.post("/api/google/disconnect")
@require_auth
def google_disconnect(user):
    db.clear_google_tokens(user["id"])
    return jsonify({"ok": True})


# ---------- ics ----------

@api.get("/api/export.ics")
@require_auth
def export_ics(user):
    items = [i for i in db.list_items(user["id"]) if i.get("calendarAt") and not i.get("completed")]
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Clera//Assistant//EN", "CALSCALE:GREGORIAN"]
    fmt = lambda d: d.strftime("%Y%m%dT%H%M%SZ")
    esc = lambda s: str(s or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")
    for item in items:
        start = datetime.fromisoformat(item["calendarAt"].replace("Z", "+00:00")).astimezone(timezone.utc)
        end = start + timedelta(minutes=30)
        lines += [
            "BEGIN:VEVENT", f"UID:{item['id']}@clera", f"DTSTAMP:{fmt(datetime.now(timezone.utc))}",
            f"DTSTART:{fmt(start)}", f"DTEND:{fmt(end)}", f"SUMMARY:{esc(item['title'])}",
        ]
        if item.get("content"):
            lines.append(f"DESCRIPTION:{esc(item['content'])}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines), mimetype="text/calendar; charset=utf-8", headers={"Content-Disposition": "attachment; filename=clera-calendar.ics"})
