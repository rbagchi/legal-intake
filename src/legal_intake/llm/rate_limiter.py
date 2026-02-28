"""Rate limiter using token bucket algorithm with SQLite persistence."""

import asyncio
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    requests_per_minute: int = 5
    requests_per_session: int = 100
    db_path: str = ":memory:"


@dataclass
class BucketState:
    """State of a token bucket."""

    tokens: float
    last_update: float
    session_count: int = 0


class RateLimiter:
    """Token bucket rate limiter with SQLite persistence."""

    def __init__(self, config: RateLimitConfig | None = None) -> None:
        self.config = config or RateLimitConfig()
        self._lock = Lock()
        self._buckets: dict[str, BucketState] = {}
        self._db_conn: sqlite3.Connection | None = None
        if self.config.db_path != ":memory:":
            self._init_db()

    def _init_db(self) -> None:
        """Initialize SQLite database for persistence."""
        Path(self.config.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db_conn = sqlite3.connect(self.config.db_path)
        self._db_conn.execute(
            """
            CREATE TABLE IF NOT EXISTS rate_limits (
                key TEXT PRIMARY KEY,
                tokens REAL,
                last_update REAL,
                session_count INTEGER
            )
        """
        )
        self._db_conn.commit()

    @contextmanager
    def _get_db_cursor(self):
        """Get database cursor with context manager."""
        if self._db_conn:
            cursor = self._db_conn.cursor()
            try:
                yield cursor
                self._db_conn.commit()
            except Exception:
                self._db_conn.rollback()
                raise
        else:
            yield None

    def _load_bucket(self, key: str) -> BucketState:
        """Load bucket state from database or memory."""
        if key in self._buckets:
            return self._buckets[key]
        if self._db_conn:
            with self._get_db_cursor() as cursor:
                if cursor:
                    cursor.execute(
                        "SELECT tokens, last_update, session_count FROM rate_limits WHERE key = ?",
                        (key,),
                    )
                    row = cursor.fetchone()
                    if row:
                        state = BucketState(
                            tokens=row[0], last_update=row[1], session_count=row[2]
                        )
                        self._buckets[key] = state
                        return state
        state = BucketState(
            tokens=float(self.config.requests_per_minute), last_update=time.time()
        )
        self._buckets[key] = state
        return state

    def _save_bucket(self, key: str, state: BucketState) -> None:
        """Save bucket state to database."""
        if self._db_conn:
            with self._get_db_cursor() as cursor:
                if cursor:
                    cursor.execute(
                        """INSERT OR REPLACE INTO rate_limits
                           (key, tokens, last_update, session_count)
                           VALUES (?, ?, ?, ?)""",
                        (key, state.tokens, state.last_update, state.session_count),
                    )

    def _refill_tokens(self, state: BucketState) -> None:
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - state.last_update
        refill_rate = self.config.requests_per_minute / 60.0
        state.tokens = min(
            float(self.config.requests_per_minute),
            state.tokens + elapsed * refill_rate,
        )
        state.last_update = now

    def try_acquire(self, key: str = "default") -> bool:
        """Try to acquire a token. Returns True if allowed."""
        with self._lock:
            state = self._load_bucket(key)
            self._refill_tokens(state)
            if state.session_count >= self.config.requests_per_session:
                return False
            if state.tokens < 1.0:
                return False
            state.tokens -= 1.0
            state.session_count += 1
            self._save_bucket(key, state)
            return True

    async def acquire(self, key: str = "default", timeout: float = 30.0) -> bool:
        """Acquire a token, waiting if necessary."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.try_acquire(key):
                return True
            await asyncio.sleep(0.1)
        return False

    def reset(self, key: str = "default") -> None:
        """Reset bucket state."""
        with self._lock:
            state = BucketState(
                tokens=float(self.config.requests_per_minute), last_update=time.time()
            )
            self._buckets[key] = state
            self._save_bucket(key, state)

    def get_status(self, key: str = "default") -> dict[str, float | int]:
        """Get current bucket status."""
        with self._lock:
            state = self._load_bucket(key)
            self._refill_tokens(state)
            return {
                "available_tokens": state.tokens,
                "max_tokens": self.config.requests_per_minute,
                "session_count": state.session_count,
                "session_limit": self.config.requests_per_session,
            }

    def close(self) -> None:
        """Close database connection."""
        if self._db_conn:
            self._db_conn.close()
            self._db_conn = None
