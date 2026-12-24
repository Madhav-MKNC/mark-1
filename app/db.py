import hashlib
import json
import os
import secrets
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from queue import Empty, LifoQueue
from threading import Lock

import psycopg
from psycopg.rows import dict_row

from app.config import Config

DEFAULT_COLORS = ["#4fd1a5", "#e0b15a"]
ENTITY_SINGULAR = {"folders": "folder", "categories": "category", "priorities": "priority"}
ENTITY_PREFIX = {"folder": "fo", "category": "ca", "priority": "pr"}
ENTITY_COLUMN = {"folder": "folder_id", "category": "category_id", "priority": "priority_id"}
POOL_SIZE = max(2, int(os.getenv("DB_POOL_SIZE") or 8))


def database_url():
    url = Config.DATABASE_URL
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    if "sslmode=" not in url and "localhost" not in url and "127.0.0.1" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def uid(prefix="id"):
    return f"{prefix}-{secrets.token_hex(6)}"


class _Pool:
    """Small thread-safe psycopg connection pool."""

    def __init__(self, size):
        self.size = size
        self._q = LifoQueue(maxsize=size)
        self._count = 0
        self._lock = Lock()

    def _new(self):
        return psycopg.connect(database_url(), row_factory=dict_row, connect_timeout=10, prepare_threshold=None, autocommit=False)

    def acquire(self):
        while True:
            try:
                conn = self._q.get_nowait()
            except Empty:
                with self._lock:
                    if self._count < self.size:
                        self._count += 1
                        try:
                            return self._new()
                        except Exception:
                            self._count -= 1
                            raise
                conn = self._q.get(timeout=15)
            if not conn.closed:
                return conn
            with self._lock:
                self._count -= 1

    def release(self, conn, broken=False):
        if broken or conn.closed:
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                self._count -= 1
            return
        try:
            self._q.put_nowait(conn)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            with self._lock:
                self._count -= 1


_pool = _Pool(POOL_SIZE)


@contextmanager
def connection():
    conn = _pool.acquire()
    broken = False
    try:
        yield conn
        conn.commit()
    except Exception:
        broken = True
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        _pool.release(conn, broken=broken)


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id text PRIMARY KEY,
  google_sub text UNIQUE NOT NULL,
  email text,
  name text,
  picture text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS auth_sessions (
  token_hash text PRIMARY KEY,
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(user_id);
CREATE TABLE IF NOT EXISTS entities (
  id text PRIMARY KEY,
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind text NOT NULL,
  name text NOT NULL,
  color text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS entities_user_kind_idx ON entities(user_id, kind);
CREATE TABLE IF NOT EXISTS items (
  id text PRIMARY KEY,
  user_id text NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind text NOT NULL,
  title text NOT NULL,
  content text NOT NULL DEFAULT '',
  raw_text text NOT NULL DEFAULT '',
  tags jsonb NOT NULL DEFAULT '[]'::jsonb,
  source text NOT NULL DEFAULT 'manual',
  priority_id text,
  category_id text,
  folder_id text,
  due_at timestamptz,
  reminder_at timestamptz,
  calendar_at timestamptz,
  completed boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  deleted_at timestamptz,
  google_event_id text
);
CREATE INDEX IF NOT EXISTS items_user_idx ON items(user_id);
CREATE INDEX IF NOT EXISTS items_user_active_idx ON items(user_id, deleted_at, created_at);
CREATE INDEX IF NOT EXISTS items_user_calendar_idx ON items(user_id, calendar_at) WHERE calendar_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS items_user_reminder_idx ON items(user_id, reminder_at) WHERE reminder_at IS NOT NULL;
CREATE TABLE IF NOT EXISTS settings (
  user_id text PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  llm_base_url text NOT NULL DEFAULT '',
  llm_api_key text NOT NULL DEFAULT '',
  llm_model text NOT NULL DEFAULT '',
  language text NOT NULL DEFAULT 'auto',
  google_tokens jsonb,
  google_calendar_email text NOT NULL DEFAULT '',
  appearance jsonb NOT NULL DEFAULT '{}'::jsonb
);
ALTER TABLE settings ADD COLUMN IF NOT EXISTS appearance jsonb NOT NULL DEFAULT '{}'::jsonb;
"""


def init_db():
    with connection() as conn:
        conn.execute(SCHEMA)


def _iso(v):
    if not v:
        return None
    if isinstance(v, str):
        return v
    return v.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _json(v, fallback):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except Exception:
            return fallback
    return v if isinstance(v, type(fallback)) else fallback


def _seed_user(conn, user_id):
    seed = [
        ("folder", "Inbox", "#4fd1a5"),
        ("category", "Personal", "#4fd1a5"),
        ("category", "Work", "#e0b15a"),
        ("category", "Ideas", "#e0b15a"),
        ("priority", "High", "#e0b15a"),
        ("priority", "Medium", "#4fd1a5"),
        ("priority", "Low", "#4fd1a5"),
    ]
    for kind, name, color in seed:
        conn.execute(
            "INSERT INTO entities (id, user_id, kind, name, color) VALUES (%s,%s,%s,%s,%s)",
            (uid(ENTITY_PREFIX[kind]), user_id, kind, name, color),
        )
    conn.execute("INSERT INTO settings (user_id, language) VALUES (%s,'auto') ON CONFLICT (user_id) DO NOTHING", (user_id,))


def upsert_user(sub, email, name, picture=""):
    with connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE google_sub = %s", (sub,)).fetchone()
        if row:
            conn.execute("UPDATE users SET email=%s, name=%s, picture=%s WHERE id=%s", (email, name, picture, row["id"]))
            user_id = str(row["id"])
        else:
            import uuid as _uuid
            user_id = str(_uuid.uuid4())
            conn.execute(
                "INSERT INTO users (id, google_sub, email, name, picture) VALUES (%s,%s,%s,%s,%s)",
                (user_id, sub, email, name, picture),
            )
        exists = conn.execute("SELECT 1 FROM entities WHERE user_id = %s LIMIT 1", (user_id,)).fetchone()
        if not exists:
            _seed_user(conn, user_id)
        return {"id": user_id, "email": email or "", "name": name or "", "picture": picture or ""}


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


_USER_CACHE = {}
_USER_CACHE_TTL = 60.0


def create_auth_session(user_id):
    token = secrets.token_hex(32)
    with connection() as conn:
        conn.execute(
            "INSERT INTO auth_sessions (token_hash, user_id, expires_at) VALUES (%s,%s, now() + interval '30 days')",
            (_hash_token(token), user_id),
        )
        conn.execute("DELETE FROM auth_sessions WHERE expires_at < now()")
    return token


def get_user_by_token(token):
    if not token:
        return None
    key = _hash_token(token)
    now = time.time()
    cached = _USER_CACHE.get(key)
    if cached and cached[0] > now:
        return dict(cached[1])
    with connection() as conn:
        row = conn.execute(
            "SELECT u.* FROM auth_sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = %s AND s.expires_at > now()",
            (key,),
        ).fetchone()
    if not row:
        _USER_CACHE.pop(key, None)
        return None
    user = dict(row)
    user["id"] = str(user["id"])
    if user.get("created_at") is not None:
        user["created_at"] = _iso(user["created_at"])
    if len(_USER_CACHE) > 2000:
        _USER_CACHE.clear()
    _USER_CACHE[key] = (now + _USER_CACHE_TTL, user)
    return user


def delete_auth_session(token):
    if not token:
        return
    key = _hash_token(token)
    _USER_CACHE.pop(key, None)
    with connection() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = %s", (key,))


def _item(row):
    if not row:
        return None
    d = dict(row)
    tags = _json(d.get("tags"), [])
    return {
        "id": d["id"],
        "kind": d["kind"],
        "title": d["title"],
        "content": d["content"] or "",
        "rawText": d["raw_text"] or "",
        "tags": tags if isinstance(tags, list) else [],
        "source": d["source"] or "manual",
        "priorityId": d["priority_id"],
        "categoryId": d["category_id"],
        "folderId": d["folder_id"],
        "dueAt": _iso(d["due_at"]),
        "reminderAt": _iso(d["reminder_at"]),
        "calendarAt": _iso(d["calendar_at"]),
        "completed": bool(d["completed"]),
        "createdAt": _iso(d["created_at"]),
        "updatedAt": _iso(d["updated_at"]),
        "completedAt": _iso(d["completed_at"]),
        "deletedAt": _iso(d["deleted_at"]),
        "googleEventId": d["google_event_id"],
    }


def list_items(user_id):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM items WHERE user_id = %s AND deleted_at IS NULL ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    return [_item(r) for r in rows]


def list_all(user_id):
    """One round trip: active items + bin."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM items WHERE user_id = %s ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    active, bin_items = [], []
    for r in rows:
        it = _item(r)
        (bin_items if it["deletedAt"] else active).append(it)
    bin_items.sort(key=lambda i: i["deletedAt"] or "", reverse=True)
    return active, bin_items


def list_bin(user_id):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM items WHERE user_id = %s AND deleted_at IS NOT NULL ORDER BY deleted_at DESC", (user_id,)
        ).fetchall()
    return [_item(r) for r in rows]


def get_item(user_id, item_id):
    with connection() as conn:
        row = conn.execute("SELECT * FROM items WHERE id = %s AND user_id = %s", (item_id, user_id)).fetchone()
    return _item(row)


def create_item(user_id, data):
    folder_id = data.get("folderId") or None
    item_id = uid("itm")
    with connection() as conn:
        if not folder_id:
            f = conn.execute(
                "SELECT id FROM entities WHERE user_id = %s AND kind = 'folder' ORDER BY created_at ASC LIMIT 1", (user_id,)
            ).fetchone()
            folder_id = f["id"] if f else None
        row = conn.execute(
            """INSERT INTO items (id, user_id, kind, title, content, raw_text, tags, source, priority_id, category_id, folder_id,
               due_at, reminder_at, calendar_at, completed, completed_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (
                item_id,
                user_id,
                "note" if data.get("kind") == "note" else "todo",
                (data.get("title") or "Untitled").strip(),
                data.get("content") or "",
                data.get("rawText") or "",
                json.dumps(data.get("tags") if isinstance(data.get("tags"), list) else []),
                data.get("source") or "manual",
                data.get("priorityId") or None,
                data.get("categoryId") or None,
                folder_id,
                data.get("dueAt") or None,
                data.get("reminderAt") or None,
                data.get("calendarAt") or data.get("dueAt") or None,
                bool(data.get("completed")),
                now_iso() if data.get("completed") else None,
            ),
        ).fetchone()
    return _item(row)


ITEM_COLUMNS = {
    "kind": "kind",
    "title": "title",
    "content": "content",
    "rawText": "raw_text",
    "tags": "tags",
    "source": "source",
    "priorityId": "priority_id",
    "categoryId": "category_id",
    "folderId": "folder_id",
    "dueAt": "due_at",
    "reminderAt": "reminder_at",
    "calendarAt": "calendar_at",
    "completed": "completed",
    "googleEventId": "google_event_id",
}


def update_item(user_id, item_id, patch):
    sets, values = [], []
    for key, col in ITEM_COLUMNS.items():
        if key in patch:
            val = patch[key]
            if key == "tags":
                val = json.dumps(val if isinstance(val, list) else [])
                sets.append(f"{col} = %s::jsonb")
            else:
                sets.append(f"{col} = %s")
            values.append(val)
    if "completed" in patch:
        sets.append("completed_at = %s")
        values.append(now_iso() if patch["completed"] else None)
    sets.append("updated_at = now()")
    values.extend([item_id, user_id])
    with connection() as conn:
        row = conn.execute(
            f"UPDATE items SET {', '.join(sets)} WHERE id = %s AND user_id = %s RETURNING *", values
        ).fetchone()
    return _item(row)


def soft_delete_item(user_id, item_id):
    with connection() as conn:
        row = conn.execute(
            "UPDATE items SET deleted_at = now(), updated_at = now() WHERE id = %s AND user_id = %s RETURNING *",
            (item_id, user_id),
        ).fetchone()
    return _item(row)


def restore_item(user_id, item_id):
    with connection() as conn:
        row = conn.execute(
            "UPDATE items SET deleted_at = NULL, updated_at = now() WHERE id = %s AND user_id = %s RETURNING *",
            (item_id, user_id),
        ).fetchone()
    return _item(row)


def purge_item(user_id, item_id):
    with connection() as conn:
        row = conn.execute("DELETE FROM items WHERE id = %s AND user_id = %s RETURNING *", (item_id, user_id)).fetchone()
    return _item(row)


def purge_items(user_id, ids):
    ids = [str(i) for i in (ids or []) if i]
    if not ids:
        return []
    with connection() as conn:
        rows = conn.execute(
            "DELETE FROM items WHERE user_id = %s AND id = ANY(%s) AND deleted_at IS NOT NULL RETURNING *",
            (user_id, ids),
        ).fetchall()
    return [_item(r) for r in rows]


def purge_all_bin(user_id):
    with connection() as conn:
        rows = conn.execute(
            "DELETE FROM items WHERE user_id = %s AND deleted_at IS NOT NULL RETURNING *", (user_id,)
        ).fetchall()
    return [_item(r) for r in rows]


def _entity(row):
    if not row:
        return None
    return {"id": row["id"], "name": row["name"], "color": row["color"], "createdAt": _iso(row["created_at"])}


def list_entities(user_id, kind):
    k = ENTITY_SINGULAR.get(kind, kind)
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM entities WHERE user_id = %s AND kind = %s ORDER BY created_at ASC", (user_id, k)
        ).fetchall()
    return [_entity(r) for r in rows]


def list_entities_all(user_id):
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM entities WHERE user_id = %s ORDER BY created_at ASC", (user_id,)
        ).fetchall()
    out = {"folders": [], "categories": [], "priorities": []}
    for r in rows:
        e = _entity(r)
        key = {"folder": "folders", "category": "categories", "priority": "priorities"}.get(r["kind"])
        if key:
            out[key].append(e)
    return out


def get_entity(user_id, kind, entity_id):
    if not entity_id:
        return None
    k = ENTITY_SINGULAR.get(kind, kind)
    with connection() as conn:
        r = conn.execute(
            "SELECT * FROM entities WHERE id = %s AND user_id = %s AND kind = %s", (entity_id, user_id, k)
        ).fetchone()
    return _entity(r)


def find_entity_by_name(user_id, kind, name):
    needle = (name or "").strip().lower()
    if not needle:
        return None
    k = ENTITY_SINGULAR.get(kind, kind)
    with connection() as conn:
        r = conn.execute(
            "SELECT * FROM entities WHERE user_id = %s AND kind = %s AND lower(name) = %s LIMIT 1", (user_id, k, needle)
        ).fetchone()
    return _entity(r)


def create_entity(user_id, kind, name, color=None):
    k = ENTITY_SINGULAR.get(kind, kind)
    entity_id = uid(ENTITY_PREFIX.get(k, "en"))
    chosen = color or DEFAULT_COLORS[0]
    with connection() as conn:
        row = conn.execute(
            "INSERT INTO entities (id, user_id, kind, name, color) VALUES (%s,%s,%s,%s,%s) RETURNING *",
            (entity_id, user_id, k, (name or "Untitled").strip(), chosen),
        ).fetchone()
    return _entity(row)


def update_entity(user_id, kind, entity_id, patch):
    k = ENTITY_SINGULAR.get(kind, kind)
    name = (patch.get("name") or "").strip()
    color = patch.get("color")
    sets, values = [], []
    if name:
        sets.append("name = %s")
        values.append(name)
    if color:
        sets.append("color = %s")
        values.append(color)
    if not sets:
        return get_entity(user_id, kind, entity_id)
    values.extend([entity_id, user_id, k])
    with connection() as conn:
        row = conn.execute(
            f"UPDATE entities SET {', '.join(sets)} WHERE id = %s AND user_id = %s AND kind = %s RETURNING *", values
        ).fetchone()
    return _entity(row)


def delete_entity(user_id, kind, entity_id):
    k = ENTITY_SINGULAR.get(kind, kind)
    with connection() as conn:
        row = conn.execute(
            "DELETE FROM entities WHERE id = %s AND user_id = %s AND kind = %s RETURNING *", (entity_id, user_id, k)
        ).fetchone()
        if not row:
            return None
        col = ENTITY_COLUMN.get(k)
        if col:
            conn.execute(
                f"UPDATE items SET {col} = NULL, updated_at = now() WHERE user_id = %s AND {col} = %s", (user_id, entity_id)
            )
    return _entity(row)


def _settings_row(conn, user_id):
    row = conn.execute("SELECT * FROM settings WHERE user_id = %s", (user_id,)).fetchone()
    if row:
        return row
    conn.execute("INSERT INTO settings (user_id, language) VALUES (%s,'auto') ON CONFLICT (user_id) DO NOTHING", (user_id,))
    return conn.execute("SELECT * FROM settings WHERE user_id = %s", (user_id,)).fetchone()


def get_settings(user_id):
    with connection() as conn:
        r = _settings_row(conn, user_id)
    tokens = _json(r["google_tokens"], None)
    return {
        "llmBaseUrl": r["llm_base_url"] or "",
        "llmApiKey": r["llm_api_key"] or "",
        "llmModel": r["llm_model"] or "",
        "language": r["language"] or "auto",
        "google": {"tokens": tokens, "calendarEmail": r["google_calendar_email"] or ""},
        "appearance": _json(r["appearance"], {}),
    }


def public_settings(settings):
    return {"appearance": settings.get("appearance") or {}}


def get_public_settings(user_id):
    return public_settings(get_settings(user_id))


def update_settings(user_id, patch):
    sets, values = [], []
    if "llmBaseUrl" in patch:
        sets.append("llm_base_url = %s")
        values.append(str(patch["llmBaseUrl"] or "").strip())
    if "llmModel" in patch:
        sets.append("llm_model = %s")
        values.append(str(patch["llmModel"] or "").strip())
    if "language" in patch:
        sets.append("language = %s")
        values.append(str(patch["language"] or "auto"))
    if "llmApiKey" in patch and patch["llmApiKey"] is not None:
        sets.append("llm_api_key = %s")
        values.append(str(patch["llmApiKey"] or "").strip())
    with connection() as conn:
        _settings_row(conn, user_id)
        if "appearance" in patch and isinstance(patch["appearance"], dict):
            cur = conn.execute("SELECT appearance FROM settings WHERE user_id = %s", (user_id,)).fetchone()
            merged = {**_json(cur["appearance"], {}), **patch["appearance"]}
            merged = {k: v for k, v in merged.items() if v is not None}
            sets.append("appearance = %s::jsonb")
            values.append(json.dumps(merged))
        if sets:
            values.append(user_id)
            conn.execute(f"UPDATE settings SET {', '.join(sets)} WHERE user_id = %s", values)
    return get_public_settings(user_id)


def set_google_tokens(user_id, tokens, email=""):
    with connection() as conn:
        _settings_row(conn, user_id)
        conn.execute(
            "UPDATE settings SET google_tokens = %s::jsonb, google_calendar_email = %s WHERE user_id = %s",
            (json.dumps(tokens) if tokens else None, email or "", user_id),
        )


def clear_google_tokens(user_id):
    with connection() as conn:
        _settings_row(conn, user_id)
        conn.execute("UPDATE settings SET google_tokens = NULL, google_calendar_email = '' WHERE user_id = %s", (user_id,))
