import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app import db
from app.config import Config

SCOPES = ["openid", "email", "profile"]
CAL_SCOPES = ["https://www.googleapis.com/auth/calendar.events", "https://www.googleapis.com/auth/userinfo.email"]
SESSION_COOKIE = "clera_session"
_STATE_TTL = 900

_http = requests.Session()
_TOKEN_CACHE = {}


def configured():
    return Config.google_configured()


def base_origin(request):
    origin = Config.APP_URL
    if origin:
        return origin.rstrip("/")
    return request.host_url.rstrip("/")


def login_redirect_uri(request):
    return Config.GOOGLE_AUTH_REDIRECT_URI or f"{base_origin(request)}/api/auth/google/callback"


def calendar_redirect_uri(request):
    return Config.GOOGLE_REDIRECT_URI or f"{base_origin(request)}/api/google/callback"


def _signer():
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="clera-oauth-state")


def make_state(payload):
    return _signer().dumps(payload)


def read_state(token):
    try:
        return _signer().loads(token or "", max_age=_STATE_TTL)
    except BadSignature:
        return None


def login_auth_url(state, redirect_uri):
    params = {
        "client_id": Config.GOOGLE_CLIENT_ID, "redirect_uri": redirect_uri,
        "response_type": "code", "access_type": "online", "prompt": "select_account",
        "state": state, "scope": " ".join(SCOPES),
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def exchange_login_code(code, redirect_uri):
    resp = _http.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": Config.GOOGLE_CLIENT_ID, "client_secret": Config.GOOGLE_CLIENT_SECRET,
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    }, timeout=20)
    if not resp.ok:
        raise RuntimeError(f"Google login token exchange failed: {resp.text[:300]}")
    access = resp.json().get("access_token")
    info_resp = _http.get("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {access}"}, timeout=20)
    if not info_resp.ok:
        raise RuntimeError(f"Google userinfo failed: {info_resp.text[:200]}")
    info = info_resp.json()
    if not info.get("sub") or not info.get("email"):
        raise RuntimeError("Google account has no email")
    return db.upsert_user(str(info["sub"]), str(info["email"]), str(info.get("name") or ""), str(info.get("picture") or ""))


def calendar_auth_url(state, redirect_uri):
    params = {
        "client_id": Config.GOOGLE_CLIENT_ID, "redirect_uri": redirect_uri, "response_type": "code",
        "access_type": "offline", "prompt": "consent", "state": state, "scope": " ".join(CAL_SCOPES),
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def exchange_calendar_code(user_id, code, redirect_uri):
    resp = _http.post("https://oauth2.googleapis.com/token", data={
        "code": code, "client_id": Config.GOOGLE_CLIENT_ID, "client_secret": Config.GOOGLE_CLIENT_SECRET,
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    }, timeout=20)
    if not resp.ok:
        raise RuntimeError(f"Token exchange failed: {resp.text[:300]}")
    tokens = resp.json()
    if tokens.get("expires_in") and not tokens.get("expiry_date"):
        tokens["expiry_date"] = int((time.time() + tokens["expires_in"]) * 1000)
    email = ""
    try:
        info = _http.get("https://www.googleapis.com/oauth2/v2/userinfo", headers={"Authorization": f"Bearer {tokens.get('access_token')}"}, timeout=20)
        if info.ok:
            email = info.json().get("email") or ""
    except Exception:
        pass
    _TOKEN_CACHE.pop(user_id, None)
    db.set_google_tokens(user_id, tokens, email)
    return email


def calendar_configured():
    return bool(Config.GOOGLE_CLIENT_ID and Config.GOOGLE_CLIENT_SECRET)


def is_connected(settings):
    tokens = (settings.get("google") or {}).get("tokens") or {}
    return bool(tokens.get("refresh_token") or tokens.get("access_token"))


def _access_token(user_id):
    now_ms = time.time() * 1000
    cached = _TOKEN_CACHE.get(user_id)
    if cached and cached[0] > now_ms:
        return cached[1]
    settings = db.get_settings(user_id)
    tokens = (settings.get("google") or {}).get("tokens") or {}
    if not tokens:
        raise RuntimeError("Google Calendar not connected")
    expiry = tokens.get("expiry_date") or 0
    if tokens.get("access_token") and expiry > now_ms + 60000:
        _TOKEN_CACHE[user_id] = (expiry - 60000, tokens["access_token"])
        return tokens["access_token"]
    if not tokens.get("refresh_token"):
        if tokens.get("access_token"):
            return tokens["access_token"]
        raise RuntimeError("Google access expired; reconnect")
    resp = _http.post("https://oauth2.googleapis.com/token", data={
        "refresh_token": tokens["refresh_token"], "client_id": Config.GOOGLE_CLIENT_ID,
        "client_secret": Config.GOOGLE_CLIENT_SECRET, "grant_type": "refresh_token",
    }, timeout=20)
    if not resp.ok:
        raise RuntimeError(f"Refresh failed: {resp.text[:300]}")
    fresh = resp.json()
    expiry_ms = int((time.time() + fresh.get("expires_in", 3600)) * 1000)
    nxt = {**tokens, "access_token": fresh.get("access_token"), "expiry_date": expiry_ms}
    db.set_google_tokens(user_id, nxt, (settings.get("google") or {}).get("calendarEmail", ""))
    _TOKEN_CACHE[user_id] = (expiry_ms - 60000, nxt["access_token"])
    return nxt["access_token"]


def _event_body(item, start_iso):
    start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    end = start + timedelta(minutes=30)
    return {
        "summary": item["title"], "description": item.get("content") or "",
        "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()},
    }


def upsert_event(user_id, item):
    if not item.get("calendarAt"):
        return None
    token = _access_token(user_id)
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if item.get("googleEventId"):
        resp = _http.put(
            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{item['googleEventId']}",
            headers=headers, json=_event_body(item, item["calendarAt"]), timeout=20,
        )
        if resp.ok:
            return item["googleEventId"]
        if resp.status_code not in (404, 410):
            raise RuntimeError(f"Calendar update failed: {resp.text[:200]}")
    resp = _http.post(
        "https://www.googleapis.com/calendar/v3/calendars/primary/events",
        headers=headers, json=_event_body(item, item["calendarAt"]), timeout=20,
    )
    if not resp.ok:
        raise RuntimeError(f"Calendar create failed: {resp.text[:200]}")
    return resp.json().get("id")


def delete_event(user_id, item):
    if not item.get("googleEventId"):
        return
    try:
        token = _access_token(user_id)
        _http.delete(
            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{item['googleEventId']}",
            headers={"Authorization": f"Bearer {token}"}, timeout=20,
        )
    except Exception as exc:
        print("Calendar delete failed:", exc)


def sync_all(user_id):
    from concurrent.futures import ThreadPoolExecutor
    settings = db.get_settings(user_id)
    if not is_connected(settings):
        return {"synced": 0, "total": 0}
    items = [i for i in db.list_items(user_id) if i.get("calendarAt")]

    def one(item):
        try:
            eid = upsert_event(user_id, item)
            if eid and eid != item.get("googleEventId"):
                db.update_item(user_id, item["id"], {"googleEventId": eid})
            return True
        except Exception as exc:
            print("Google sync all failed for", item["id"], exc)
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(one, items))
    return {"synced": sum(1 for r in results if r), "total": len(items)}
