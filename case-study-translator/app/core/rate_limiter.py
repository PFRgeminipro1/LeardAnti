from __future__ import annotations

import asyncio
import os
import random
import time
from collections import deque
from typing import Any, Awaitable, Callable


class RateLimitCircuitOpenError(RuntimeError):
    """Raised when the cloud provider circuit breaker is temporarily open due to quota limits."""


class RetryableRateLimitError(RuntimeError):
    """Raised when an upstream API responds with HTTP 429 or 503."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class AsyncQuotaGuard:
    """
    Protects Free-Tier AI/TTS API accounts from burst bans and HTTP 429 errors:
    1. Sliding-window RPM (Requests Per Minute) & TPM (Tokens Per Minute) throttling
    2. Exponential Backoff + Jitter honoring upstream Retry-After headers
    3. Circuit Breaker that pauses upstream calls when repeated 429s occur
    """

    def __init__(
        self,
        max_rpm: int | None = None,
        max_tpm: int | None = None,
        window_seconds: float = 60.0,
        circuit_cooldown_seconds: float = 45.0,
    ) -> None:
        self.max_rpm = int(max_rpm or os.getenv("MAX_RPM", "10"))
        self.max_tpm = int(max_tpm or os.getenv("MAX_TPM", "120000"))
        self.window_seconds = window_seconds
        self.circuit_cooldown_seconds = circuit_cooldown_seconds

        self._lock = asyncio.Lock()
        self._request_timestamps: deque[float] = deque()
        self._token_ledger: deque[tuple[float, int]] = deque()
        self._circuit_open_until: float = 0.0
        self.total_wait_events: int = 0

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._request_timestamps and self._request_timestamps[0] <= cutoff:
            self._request_timestamps.popleft()
        while self._token_ledger and self._token_ledger[0][0] <= cutoff:
            self._token_ledger.popleft()

    @property
    def is_circuit_open(self) -> bool:
        return time.monotonic() < self._circuit_open_until

    def get_status(self) -> dict[str, Any]:
        now = time.monotonic()
        self._prune(now)
        used_tokens = sum(tokens for _, tokens in self._token_ledger)
        return {
            "max_rpm": self.max_rpm,
            "current_rpm": len(self._request_timestamps),
            "max_tpm": self.max_tpm,
            "current_tpm": used_tokens,
            "circuit_open": now < self._circuit_open_until,
            "circuit_remaining_seconds": max(0.0, round(self._circuit_open_until - now, 1)),
            "total_wait_events": self.total_wait_events,
        }

    async def acquire(self, estimated_tokens: int = 200) -> int:
        """Wait politely until sending `estimated_tokens` stays within RPM & TPM limits."""
        waits = 0
        budget_needed = min(max(1, estimated_tokens), self.max_tpm)

        while True:
            async with self._lock:
                now = time.monotonic()
                if now < self._circuit_open_until:
                    raise RateLimitCircuitOpenError(
                        f"Circuit breaker open for {self._circuit_open_until - now:.1f}s to protect API key."
                    )

                self._prune(now)
                rpm_used = len(self._request_timestamps)
                tpm_used = sum(t for _, t in self._token_ledger)

                if rpm_used < self.max_rpm and (tpm_used + budget_needed) <= self.max_tpm:
                    self._request_timestamps.append(now)
                    self._token_ledger.append((now, budget_needed))
                    return waits

                earliest_req_wait = (
                    (self._request_timestamps[0] + self.window_seconds - now)
                    if rpm_used >= self.max_rpm and self._request_timestamps
                    else 0.0
                )
                earliest_tok_wait = (
                    (self._token_ledger[0][0] + self.window_seconds - now)
                    if (tpm_used + budget_needed) > self.max_tpm and self._token_ledger
                    else 0.0
                )
                sleep_for = max(0.05, earliest_req_wait, earliest_tok_wait)
                self.total_wait_events += 1
                waits += 1

            await asyncio.sleep(sleep_for)

    async def execute_with_backoff(
        self,
        coro_factory: Callable[[], Awaitable[Any]],
        estimated_tokens: int = 200,
        max_retries: int = 3,
        base_delay: float = 1.0,
    ) -> tuple[Any, int]:
        """Run an async API call under RPM/TPM control with exponential backoff on 429/503."""
        waits = await self.acquire(estimated_tokens=estimated_tokens)
        last_err: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                result = await coro_factory()
                return result, waits
            except RetryableRateLimitError as err:
                last_err = err
                waits += 1
                self.total_wait_events += 1
                if attempt >= max_retries:
                    self._circuit_open_until = time.monotonic() + self.circuit_cooldown_seconds
                    raise RateLimitCircuitOpenError(
                        f"Upstream rate limit persisted after {max_retries} retries; opening circuit breaker."
                    ) from err

                delay = (
                    float(err.retry_after)
                    if err.retry_after is not None and err.retry_after > 0
                    else base_delay * (2**attempt) + random.uniform(0.05, 0.35)
                )
                await asyncio.sleep(min(delay, 30.0))

        raise RuntimeError("Unexpected retry loop exit") from last_err

