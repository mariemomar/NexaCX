import asyncio
import time
from dataclasses import dataclass
from enum import Enum
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpenError(Exception):
    """Raised when calls are blocked because the downstream circuit is OPEN."""

    def __init__(self, service_name: str, retry_after_seconds: float) -> None:
        self.service_name = service_name
        self.retry_after_seconds = max(0.0, round(retry_after_seconds, 2))
        super().__init__(
            f"Circuit breaker OPEN for '{service_name}'; retry after {self.retry_after_seconds}s."
        )


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    recovery_timeout_seconds: float = 30.0
    half_open_max_calls: int = 1


class AsyncCircuitBreaker:
    def __init__(
        self,
        name: str,
        config: CircuitBreakerConfig | None = None,
        is_failure_exception: Callable[[BaseException], bool] | None = None,
    ) -> None:
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._is_failure_exception = is_failure_exception or (lambda _: True)
        self._lock = asyncio.Lock()
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._half_open_in_flight = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> CircuitState:
        return self._state

    async def _before_call(self) -> None:
        async with self._lock:
            now = time.monotonic()

            if self._state == CircuitState.OPEN:
                assert self._opened_at is not None
                elapsed = now - self._opened_at
                if elapsed >= self.config.recovery_timeout_seconds:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_in_flight = 0
                else:
                    raise CircuitBreakerOpenError(
                        service_name=self.name,
                        retry_after_seconds=self.config.recovery_timeout_seconds - elapsed,
                    )

            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_in_flight >= self.config.half_open_max_calls:
                    raise CircuitBreakerOpenError(
                        service_name=self.name,
                        retry_after_seconds=self.config.recovery_timeout_seconds,
                    )
                self._half_open_in_flight += 1

    async def _on_success(self) -> None:
        async with self._lock:
            if self._state in (CircuitState.HALF_OPEN, CircuitState.CLOSED):
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._half_open_in_flight = 0
                self._opened_at = None

    async def _on_failure(self, exc: BaseException) -> None:
        if not self._is_failure_exception(exc):
            # Business/validation errors (e.g., 400/404) do not mean the payment service is down
            async with self._lock:
                if self._state == CircuitState.HALF_OPEN:
                    self._half_open_in_flight = max(0, self._half_open_in_flight - 1)
            return

        async with self._lock:
            now = time.monotonic()
            if self._state == CircuitState.HALF_OPEN:
                self._half_open_in_flight = 0
                self._state = CircuitState.OPEN
                self._opened_at = now
                return

            self._failure_count += 1
            if self._failure_count >= self.config.failure_threshold:
                self._state = CircuitState.OPEN
                self._opened_at = now

    async def call(self, coro_fn: Callable[[], Awaitable[T]]) -> T:
        await self._before_call()
        try:
            result = await coro_fn()
        except BaseException as exc:
            await self._on_failure(exc)
            raise
        await self._on_success()
        return result