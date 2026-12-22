"""Small in-memory write limiter (per client IP, per process).

POSTs are limited generally; /api/auth/* has a much stricter budget to slow
password guessing. Use a shared store (e.g. Redis) if you run several instances.
"""
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limit: int = 60, auth_limit: int = 10, window: int = 60):
        super().__init__(app)
        self.limit, self.auth_limit, self.window = limit, auth_limit, window
        self.hits: dict[tuple[str, str], deque] = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if request.method != "POST":
            return await call_next(request)
        is_auth = request.url.path.startswith("/api/auth/")
        limit = self.auth_limit if is_auth else self.limit
        if limit <= 0:
            return await call_next(request)
        fwd = request.headers.get("x-forwarded-for", "")
        ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")
        key = (ip, "auth" if is_auth else "api")
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= limit:
            return JSONResponse({"detail": "Too many requests, slow down."}, status_code=429)
        q.append(now)
        if len(self.hits) > 10_000:
            self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v})
        return await call_next(request)
