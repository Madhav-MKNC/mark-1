import os
import re
import time
from threading import Lock


class KeyPool:
    def __init__(self, name, keys, cooldown=60.0):
        self.name = name
        self.keys = keys
        self.turn = 0
        self.cool = {}
        self.cooldown = cooldown
        self.lock = Lock()

    def ordered(self):
        n = len(self.keys)
        now = time.time()
        fresh, cooling = [], []
        with self.lock:
            start = self.turn
        for i in range(n):
            idx = (start + i) % n
            (cooling if self.cool.get(idx, 0) > now else fresh).append(idx)
        return [(idx, self.keys[idx]) for idx in fresh + cooling]

    def mark_cool(self, idx, seconds=0):
        self.cool[idx] = time.time() + (seconds or self.cooldown)

    def advance(self, idx):
        if self.keys:
            self.turn = (idx + 1) % len(self.keys)

    def status(self):
        now = time.time()
        return {"count": len(self.keys), "cooling": sum(1 for v in self.cool.values() if v > now)}


def _collect(patterns):
    keys = []
    for name in sorted(os.environ):
        val = (os.environ.get(name) or "").strip()
        if not val:
            continue
        if any(p.search(name) for p in patterns):
            if val not in keys:
                keys.append(val)
    return keys


GROQ_PATTERNS = [re.compile(r"^GROQ_API_KEY$"), re.compile(r"^GROQ_API_KEY_{0,2}\d+", re.I), re.compile(r"^GROQ_KEY_{0,2}\d*", re.I)]
OR_PATTERNS = [re.compile(r"^OPENROUTER_API_KEY$"), re.compile(r"^OPENROUTER_API_KEY_{0,2}\d+", re.I), re.compile(r"^OPENROUTER_KEY_{0,2}\d*", re.I)]

groq_pool = KeyPool("groq", _collect(GROQ_PATTERNS))
openrouter_pool = KeyPool("openrouter", _collect(OR_PATTERNS))
openai_keys = _collect([re.compile(r"^OPENAI_API_KEY$"), re.compile(r"^OPENAI_API_KEY_{0,2}\d+", re.I)])


class RetryableError(Exception):
    def __init__(self, message, status=None, cooldown=0):
        super().__init__(message)
        self.status = status
        self.cooldown = cooldown
        self.retryable = status not in (400, 404, 422)


def with_rotation(pool, fn):
    if not pool.keys:
        raise RetryableError(f"No {pool.name} API keys configured")
    last = None
    for idx, key in pool.ordered():
        try:
            result = fn(key)
            pool.advance(idx)
            return result
        except RetryableError as exc:
            last = exc
            if not exc.retryable:
                raise
            pool.mark_cool(idx, exc.cooldown)
    raise last or RetryableError(f"All {pool.name} keys failed")
