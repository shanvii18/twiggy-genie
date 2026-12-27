"""Request ids, one log line per request, and simple rate limits.

Logs never contain headers, bodies or query strings, so no token or password lands there.
Rate limits are kept in memory: enough for one server, they reset on restart.
"""
import json
import logging
import os
import time
import uuid
from collections import defaultdict, deque

logger = logging.getLogger("twiggy")
logger.setLevel(logging.INFO)
logger.propagate = False  # or every line is printed twice
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())

# path -> requests allowed per minute from one address
LIMITS = {
    "/api/eval/token": int(os.getenv("EVAL_TOKEN_PER_MINUTE", "120")),
    "/api/chat": int(os.getenv("CHAT_PER_MINUTE", "20")),
    "/api/demo": 20,
    "/api/attacks": 30,
    "/api/auth/login": 20,
    "/api/auth/signup": 20,
}
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def _address(scope, headers) -> str:
    # Behind the host's proxy the real address is in X-Forwarded-For.
    forwarded = headers.get(b"x-forwarded-for", b"").decode().split(",")[0].strip()
    return forwarded or (scope.get("client") or ("unknown",))[0]


def too_many(path: str, address: str, now: float) -> bool:
    if path not in LIMITS:
        return False
    hits = _hits[(path, address)]
    while hits and now - hits[0] > 60:
        hits.popleft()
    if len(hits) >= LIMITS[path]:
        return True
    hits.append(now)
    return False


class RequestLog:
    """Plain ASGI middleware, so streaming responses pass straight through."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid.uuid4().hex[:12]
        started = time.monotonic()
        status = [500]

        async def send_with_id(message):
            if message["type"] == "http.response.start":
                status[0] = message["status"]
                if scope["path"].startswith(("/static/photos/", "/static/dishes/", "/static/art/")):
                    message["headers"] = [*message["headers"], (b"cache-control", b"public, max-age=86400")]
                message["headers"] = [*message["headers"], (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            address = _address(scope, dict(scope["headers"]))
            if scope["method"] == "POST" and too_many(scope["path"], address, started):
                body = json.dumps({"detail": "Too many requests, wait a minute."}).encode()
                await send_with_id({
                    "type": "http.response.start", "status": 429,
                    "headers": [(b"content-type", b"application/json"), (b"retry-after", b"60")],
                })
                await send({"type": "http.response.body", "body": body})
            else:
                await self.app(scope, receive, send_with_id)
        finally:
            logger.info(json.dumps({
                "request_id": request_id, "method": scope["method"], "path": scope["path"],
                "status": status[0], "ms": round((time.monotonic() - started) * 1000),
            }))
