# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

- `npm install && npm run build` - build React frontend into `static/`
- `python app.py` - run Flask app on `0.0.0.0:5000`, serves UI + API same origin
- `npm run dev:web` - Vite dev server on `0.0.0.0:5173` proxying `/api` to Flask on `5000`
- `pip install -r requirements.txt` - install Python dependencies
- `npx tsc --noEmit` - typecheck frontend
- `python -m py_compile app.py db.py llm.py keys_rot.py parser.py creator.py voice.py assistant.py google_cal.py` - syntax check backend

## Architecture

Clera is a local-first personal assistant: todos, notes, reminders, calendar events, and a bin, controlled by continuous voice or text. Flask backend + React/Vite frontend; single-origin port 5000.

- `app.py` - Flask routes and auth middleware. Session cookie `clera_session` (HttpOnly). Auth routes under `/api/auth` (Google sign-in only); all other `/api/*` routes require signed-in user. Serves `static/` build. `db.init_db()` runs on import.
- `db.py` - Supabase Postgres via `DATABASE_URL` (`psycopg`, `dict_row`). Schema auto-created. Tables `users`, `auth_sessions`, `entities`, `items`, `settings`; every row scoped by user_id. Auth sessions store SHA-256 token hash. New users seeded folders/categories/priorities.
- `keys_rot.py` - collects numbered env keys (`GROQ_API_KEY__1__NAME`, `OPENROUTER_API_KEY__1__NAME`, plus single `GROQ_API_KEY`/`OPENROUTER_API_KEY`) into rotating pools; retries with cooldown on 429/402/5xx.
- `llm.py` - STT provider priority Groq `whisper-large-v3` -> OpenAI Whisper -> OpenRouter audio; Groq/OpenAI use multipart `/audio/transcriptions`; OpenRouter uses chat `input_audio`. OpenRouter structuring (`structure_item`) with JSON extraction + `modelChain` free-model fallback on 400/402/404/422/429; `chat_tools` for assistant tool calling. Reasoning disabled in OpenRouter requests.
- `parser.py` - English/Hindi/Hinglish intent + date/time parser (local assistant fallback + date hints).
- `creator.py` - `create_structured_item` / `append_to_structured_item`: raw transcript -> OpenRouter structuring (local fallback) -> resolve/create entities -> save -> Google Calendar sync. All assistant/voice items go through here.
- `voice.py` - in-memory live voice sessions keyed by session id, bound to user id. Holds full transcript, pending dictation buffer, lastItemId, messages/events. Detects command triggers ("save this as ... note", "add this too to same note", direct commands) while recording. `finish` auto-saves leftover pending.
- `assistant.py` - Local intent execution `run_local` plus OpenRouter tool-calling (`create_item`, `update_item`, `delete_item`, `create_entity`, `list_items`, `empty_bin`, `navigate`).
- `google_cal.py` - Google OAuth for sign-in (SCOPES openid/email/profile) and Calendar sync (SCOPES calendar.events/userinfo.email). Redirect URIs derived from `APP_URL` or request host; optional env overrides `GOOGLE_AUTH_REDIRECT_URI`, `GOOGLE_REDIRECT_URI`.
- `src/voice.ts` - PCM recorder (AudioContext -> 16k mono WAV chunks with overlap, RMS VAD, 5s silence auto-stop). Chunks -> `/api/transcribe` -> deduped text appended to server session. No Web Speech API.
- `src/App.tsx`, `src/styles.css` - React UI. Theme limited to 4 colors: obsidian `#08090b`, ivory `#f4f1ea`, emerald `#4fd1a5`, amber `#e0b15a`. Mobile layout: fixed bottom nav, bottom-sheet modals, sticky topbar. Custom `Dropdown` component replaces native selects.

## Env

`DATABASE_URL` (Supabase pooler, port 6543), `APP_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GROQ_API_KEY` (+ numbered), `OPENROUTER_API_KEY` (+ numbered), `OPENROUTER_MODEL`, `OPENROUTER_STT_MODEL`, `STT_MODEL`.
