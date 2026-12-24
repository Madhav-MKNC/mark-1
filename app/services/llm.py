import os
import re
import json
import urllib.parse
import requests
from requests.adapters import HTTPAdapter

from app.services.keys import groq_pool, openrouter_pool, openai_keys, with_rotation, RetryableError

_SESSION = requests.Session()
_adapter = HTTPAdapter(pool_connections=16, pool_maxsize=32, max_retries=0)
_SESSION.mount("https://", _adapter)
_SESSION.mount("http://", _adapter)

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
OPENAI_URL = "https://api.openai.com/v1/audio/transcriptions"
from app.config import Config
OR_BASE = Config.OPENROUTER_BASE_URL
OR_MODEL = Config.OPENROUTER_MODEL
OR_STT_MODEL = Config.OPENROUTER_STT_MODEL
OR_FALLBACK_MODELS = [
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "z-ai/glm-5.3:free",
]


def _status_error(resp, label):
    text = resp.text[:300]
    cooldown = 0
    retry = resp.headers.get("retry-after")
    if retry:
        try:
            cooldown = min(float(retry), 600)
        except ValueError:
            pass
    return RetryableError(f"{label} {resp.status_code}: {text}", status=resp.status_code, cooldown=cooldown)


def _lang_code(lang):
    if not lang or lang == "auto":
        return ""
    if lang.startswith("hi"):
        return "hi"
    if lang.startswith("en"):
        return "en"
    return lang.split("-")[0]


def _whisper(base_url, key, model, wav_bytes, lang, label):
    files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
    data = {
        "model": model,
        "response_format": "json",
        "temperature": "0",
        "prompt": "Transcribe verbatim in the original language and script. The speaker may mix Hindi and English (Hinglish) in the same sentence; keep both exactly as spoken, do not translate, do not transliterate English words, and do not drop words. Punctuate naturally.",
    }
    code = _lang_code(lang)
    if code:
        data["language"] = code
    resp = _SESSION.post(base_url, headers={"Authorization": f"Bearer {key}"}, files=files, data=data, timeout=30)
    if not resp.ok:
        raise _status_error(resp, label)
    return (resp.json().get("text") or "").strip()


def _groq(base64_wav, lang):
    import base64
    wav = base64.b64decode(base64_wav)
    model = (Config.STT_MODEL or "whisper-large-v3-turbo").strip()
    return with_rotation(groq_pool, lambda key: _whisper(GROQ_URL, key, model, wav, lang, "Groq STT"))


def _openai(base64_wav, lang):
    import base64
    wav = base64.b64decode(base64_wav)
    model = (Config.STT_MODEL or "whisper-1").strip()
    last = None
    for key in openai_keys:
        try:
            return _whisper(OPENAI_URL, key, model, wav, lang, "OpenAI STT")
        except RetryableError as exc:
            last = exc
    raise last or RetryableError("No OpenAI keys")


def _openrouter(base64_wav, lang):
    lang_hint = (
        "The speaker may speak Hindi or Hinglish." if lang == "hi-IN"
        else "The speaker speaks English (possibly Indian English or Hinglish)." if lang and lang.startswith("en")
        else "The speaker may speak English, Hindi, or Hinglish."
    )
    system = (
        "You are a highly accurate speech-to-text engine. Transcribe the audio verbatim, exactly as spoken, in the original language and script. "
        "Do not translate, do not summarize, do not add commentary, labels, timestamps, or quotation marks. "
        "Keep code-mixed Hinglish natural. Preserve punctuation. If the audio is silence or noise, return an empty string. "
        "Output only the transcript text."
    )
    models = []
    for m in [OR_STT_MODEL, "google/gemini-helium", "xiaomi/mimo-v2.6-flash-mopd"]:
        if m and m not in models:
            models.append(m)

    def call(key):
        last = None
        for model in models:
            body = {
                "model": model,
                "temperature": 0,
                "max_tokens": 2000,
                "reasoning": {"enabled": False},
                "messages": [
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"{lang_hint} Transcribe this audio."},
                            {"type": "input_audio", "input_audio": {"data": base64_wav, "format": "wav"}},
                        ],
                    },
                ],
            }
            resp = _SESSION.post(
                f"{OR_BASE}/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "Clera Assistant"},
                json=body,
                timeout=30,
            )
            if not resp.ok:
                last = _status_error(resp, "OpenRouter STT")
                if resp.status_code in (400, 404, 422):
                    continue
                raise last
            content = resp.json()["choices"][0]["message"].get("content") or ""
            if isinstance(content, list):
                content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
            return re.sub(r"^```[a-z]*\n?|\n?```$", "", content.strip(), flags=re.I).strip()
        raise last or RetryableError("No audio-capable OpenRouter model")

    return with_rotation(openrouter_pool, call)


def stt_provider():
    if groq_pool.keys:
        return "groq"
    if openai_keys:
        return "openai"
    if openrouter_pool.keys:
        return "openrouter"
    return "none"


def public_stt_status():
    p = stt_provider()
    model = (
        (Config.STT_MODEL or "whisper-large-v3-turbo") if p == "groq"
        else (Config.STT_MODEL or "whisper-1") if p == "openai"
        else OR_STT_MODEL if p == "openrouter" else ""
    )
    return {
        "provider": p,
        "model": model.strip(),
        "ready": p != "none",
        "groq": groq_pool.status(),
        "openrouter": openrouter_pool.status(),
        "openai": {"count": len(openai_keys), "cooling": 0},
    }


def transcribe_audio(base64_wav, lang="auto"):
    p = stt_provider()
    if p == "groq":
        return _groq(base64_wav, lang)
    if p == "openai":
        return _openai(base64_wav, lang)
    if p == "openrouter":
        return _openrouter(base64_wav, lang)
    raise RuntimeError("No speech-to-text provider configured. Add GROQ_API_KEY to .env")


def extract_json(text):
    if not text:
        return None
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    s, e = cleaned.find("{"), cleaned.rfind("}")
    if s >= 0 and e > s:
        try:
            return json.loads(cleaned[s:e + 1])
        except Exception:
            pass
    return None


def model_chain(preferred):
    out = []
    for m in [preferred] + OR_FALLBACK_MODELS:
        if m and m not in out:
            out.append(m)
    return out


def _chat_raw(key, body):
    resp = _SESSION.post(
        f"{OR_BASE}/chat/completions",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "Clera Assistant"},
        json={"reasoning": {"enabled": False}, **body},
        timeout=45,
    )
    if not resp.ok:
        raise _status_error(resp, "OpenRouter")
    return resp.json()


def chat(messages, opts=None, settings_llm_key=""):
    opts = opts or {}
    preferred = (Config.OPENROUTER_MODEL or settings_llm_key or OR_MODEL).strip()
    last = None
    for model in model_chain(preferred):
        body = {
            "model": model,
            "messages": messages,
            "temperature": opts.get("temperature", 0.2),
            "max_tokens": opts.get("maxTokens", 1500),
        }
        if opts.get("json"):
            body["response_format"] = {"type": "json_object"}
        try:
            if openrouter_pool.keys:
                data = with_rotation(openrouter_pool, lambda key: _chat_raw(key, body))
            elif settings_llm_key:
                data = _chat_raw(settings_llm_key, body)
            else:
                raise RetryableError("OPENROUTER_API_KEY is not set")
            content = data["choices"][0]["message"].get("content") or ""
            if isinstance(content, list):
                content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
            return content
        except RetryableError as exc:
            last = exc
            if exc.status and exc.status not in (400, 402, 404, 422, 429):
                raise
    raise last or RetryableError("All OpenRouter models failed")


def chat_tools(messages, tools, opts=None):
    opts = opts or {}
    preferred = (Config.OPENROUTER_MODEL or OR_MODEL).strip()
    last = None
    for model in model_chain(preferred):
        body = {
            "model": model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": opts.get("temperature", 0.2),
            "max_tokens": opts.get("maxTokens", 2000),
        }
        try:
            if openrouter_pool.keys:
                return with_rotation(openrouter_pool, lambda key: _chat_raw(key, body))
            raise RetryableError("OPENROUTER_API_KEY is not set")
        except RetryableError as exc:
            last = exc
            if exc.status and exc.status not in (400, 402, 404, 422, 429):
                raise
    raise last or RetryableError("All OpenRouter models failed")


def public_openrouter_status():
    ready = bool(openrouter_pool.keys) or bool(Config.OPENROUTER_MODEL) and bool(__import__("os").getenv("OPENROUTER_API_KEY"))
    return {
        "ready": ready,
        "model": OR_MODEL,
        "sttModel": OR_STT_MODEL,
        "keySource": "env" if openrouter_pool.keys else "none",
        "keys": openrouter_pool.status(),
    }


def structure_item(raw_text, kind="note", hints=None, entities=None, now=None):
    hints = hints or {}
    entities = entities or {}
    system = (
        "You clean and structure voice notes and tasks for a personal assistant app. "
        "Return ONLY valid JSON with this exact shape: "
        '{"title": string, "kind": "note"|"todo", "content": string, "tags": string[], "category": string, "folder": string, "priority": string, "dueAt": string|null, "reminderAt": string|null}. '
        "Rules: title is short, specific, max 9 words. content is the cleaned, corrected, well-organized text (markdown headings/bullets when useful); preserve every fact, name, number and action item from the raw transcript, remove filler words and speech disfluencies. "
        'kind is "todo" when the user is asking to do a task/reminder, otherwise "note". '
        "Tags are 1-4 short lowercase topic tags. Prefer existing categories/folders/priorities when they fit; otherwise suggest concise new names (PascalCase for folders/categories, e.g. Work, Personal). "
        "priority must be one of existing priorities or one of Low/Medium/High. "
        "dueAt/reminderAt must be ISO 8601 strings in local timezone only if the transcript or hints mention a time/date, otherwise null. "
        "If hints specify title/priority/category/folder/kind, honor them exactly. "
        f"Current local time: {now or ''}. "
        f"Existing categories: {json.dumps(entities.get('categories', []))}. Existing folders: {json.dumps(entities.get('folders', []))}. Existing priorities: {json.dumps(entities.get('priorities', []))}."
    )
    user = json.dumps({"rawTranscript": raw_text, "kindHint": kind, "hints": hints})
    try:
        content = chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            {"temperature": 0.1, "json": True, "maxTokens": 1600},
        )
    except Exception:
        content = chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            {"temperature": 0.1, "maxTokens": 1600},
        )
    parsed = extract_json(content)
    if not isinstance(parsed, dict):
        raise ValueError("OpenRouter returned invalid JSON for item structuring")
    return normalize_structured(parsed, raw_text, kind, hints)


def normalize_structured(parsed, raw_text, kind_hint, hints):
    def s(v):
        return v.strip() if isinstance(v, str) else ""

    title = s(hints.get("title")) or s(parsed.get("title")) or fallback_title(raw_text)
    kind = hints.get("kind") if hints.get("kind") in ("note", "todo") else (
        "todo" if parsed.get("kind") == "todo" else "note" if parsed.get("kind") == "note" else "todo" if kind_hint == "todo" else "note"
    )
    content = s(parsed.get("content")) or s(raw_text)
    tags = []
    if isinstance(parsed.get("tags"), list):
        for t in parsed["tags"]:
            tag = str(t or "").lstrip("#").strip().lower()
            if tag and tag not in tags:
                tags.append(tag)

    def iso(v):
        if not isinstance(v, str) or not v:
            return None
        from datetime import datetime, timezone
        try:
            dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.astimezone()
            return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        except ValueError:
            return None

    return {
        "title": title or "Untitled",
        "kind": kind,
        "content": content or raw_text or "",
        "tags": tags[:6],
        "category": s(hints.get("category")) or s(parsed.get("category")) or None,
        "folder": s(hints.get("folder")) or s(parsed.get("folder")) or None,
        "priority": s(hints.get("priority")) or s(parsed.get("priority")) or None,
        "dueAt": iso(hints.get("dueAt")) or iso(parsed.get("dueAt")),
        "reminderAt": iso(hints.get("reminderAt")) or iso(parsed.get("reminderAt")),
    }


def fallback_title(raw):
    clean = re.sub(r"\s+", " ", str(raw or "")).strip()
    if not clean:
        return "Untitled"
    words = " ".join(clean.split(" ")[:8])
    words = re.sub(r"[.,;:!?]+$", "", words)
    return words[:61].rstrip() + "..." if len(words) > 64 else words


def local_structure(raw_text, kind="note", hints=None, due_at=None, reminder_at=None):
    hints = hints or {}
    return {
        "title": hints.get("title") or hints.get("suggestedTitle") or fallback_title(raw_text),
        "kind": hints.get("kind") or kind,
        "content": raw_text.strip(),
        "tags": hints.get("tags") or [],
        "category": hints.get("category"),
        "folder": hints.get("folder"),
        "priority": hints.get("priority"),
        "dueAt": hints.get("dueAt") or due_at,
        "reminderAt": hints.get("reminderAt") or reminder_at,
    }
