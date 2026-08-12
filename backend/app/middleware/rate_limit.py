from __future__ import annotations

from collections import defaultdict, deque
import hashlib
import hmac
import ipaddress
from threading import Lock
from time import monotonic

from fastapi import Request

from app.core.config import settings
from app.core.exceptions import SurveyError


class InProcessRateLimiter:
    """Bounded pilot limiter. Limits are approximate across multiple workers."""

    def __init__(self, *, maximum_keys: int = 50_000) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._maximum_keys = maximum_keys

    def enforce(self, key: str, *, limit: int, window_seconds: int) -> None:
        now = monotonic()
        cutoff = now - window_seconds
        with self._lock:
            events = self._events[key]
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                raise SurveyError("rate_limited", "Too many attempts. Please wait and try again.", 429)
            events.append(now)
            if len(self._events) > self._maximum_keys:
                for stale_key in list(self._events)[: max(1, self._maximum_keys // 20)]:
                    if not self._events[stale_key] or self._events[stale_key][-1] <= cutoff:
                        self._events.pop(stale_key, None)
                while len(self._events) > self._maximum_keys:
                    self._events.pop(next(iter(self._events)))


def _trusted_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks = []
    for value in settings.proxy_networks:
        try:
            networks.append(ipaddress.ip_network(value, strict=False))
        except ValueError:
            continue
    return networks


def client_address(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        return peer
    if any(peer_ip in network for network in _trusted_networks()):
        forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        try:
            return str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass
    return str(peer_ip)


public_rate_limiter = InProcessRateLimiter()
admin_login_rate_limiter = InProcessRateLimiter(maximum_keys=25_000)


def admin_login_limiter_key(request: Request, email: str) -> str:
    """Use an HMAC so limiter storage never retains a raw administrator email."""
    email_digest = hmac.new(
        settings.identifier_hash_secret.encode("utf-8"),
        f"tvet-prime-admin-login-limiter-v1:{email.strip().lower()}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"admin-login:{client_address(request)}:{email_digest}"
