"""Small in-memory write limiter (per client IP, per process).

Good enough to blunt abuse of a public demo; use a shared store (Redis) or a
gateway-level limiter if you run more than one instance.
"""
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limit: int = 60, window: int = 60):
        super().__init__(app)
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request, call_next):
        if request.method != "POST" or self.limit <= 0:
            return await call_next(request)
        fwd = request.headers.get("x-forwarded-for", "")
        ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown")
        now = time.monotonic()
        q = self.hits[ip]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.limit:
            return JSONResponse({"detail": "Too many requests, slow down."}, status_code=429)
        q.append(now)
        if len(self.hits) > 10_000:  # bound memory
            self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v})
        return await call_next(request)
