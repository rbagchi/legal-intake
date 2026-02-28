"""Tests for rate limiter implementation."""

import asyncio
import tempfile
import time

import pytest

from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter


class TestRateLimiterInit:
    """Tests for rate limiter initialization."""

    def test_default_init(self):
        """Test default initialization."""
        limiter = RateLimiter()
        assert limiter.config.requests_per_minute == 5
        assert limiter.config.requests_per_session == 100
        assert limiter.config.db_path == ":memory:"

    def test_custom_config(self):
        """Test custom configuration."""
        config = RateLimitConfig(requests_per_minute=10, requests_per_session=50)
        limiter = RateLimiter(config)
        assert limiter.config.requests_per_minute == 10
        assert limiter.config.requests_per_session == 50

    def test_persistent_db(self):
        """Test persistent database."""
        with tempfile.NamedTemporaryFile(suffix=".db") as f:
            config = RateLimitConfig(db_path=f.name)
            limiter = RateLimiter(config)
            assert limiter.config.db_path == f.name
            limiter.close()


class TestRateLimiterAcquire:
    """Tests for token acquisition."""

    def test_try_acquire_success(self):
        """Test successful acquisition."""
        limiter = RateLimiter()
        assert limiter.try_acquire("test") is True

    def test_try_acquire_multiple(self):
        """Test multiple acquisitions."""
        config = RateLimitConfig(requests_per_minute=3)
        limiter = RateLimiter(config)
        assert limiter.try_acquire("test") is True
        assert limiter.try_acquire("test") is True
        assert limiter.try_acquire("test") is True
        assert limiter.try_acquire("test") is False

    def test_try_acquire_different_keys(self):
        """Test different keys have separate buckets."""
        config = RateLimitConfig(requests_per_minute=2)
        limiter = RateLimiter(config)
        assert limiter.try_acquire("key1") is True
        assert limiter.try_acquire("key1") is True
        assert limiter.try_acquire("key2") is True
        assert limiter.try_acquire("key1") is False
        assert limiter.try_acquire("key2") is True

    def test_try_acquire_session_limit(self):
        """Test session limit enforcement."""
        config = RateLimitConfig(requests_per_minute=100, requests_per_session=2)
        limiter = RateLimiter(config)
        assert limiter.try_acquire("test") is True
        assert limiter.try_acquire("test") is True
        assert limiter.try_acquire("test") is False

    @pytest.mark.asyncio
    async def test_acquire_waits(self):
        """Test async acquire waits for token."""
        config = RateLimitConfig(requests_per_minute=60)
        limiter = RateLimiter(config)
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        result = await limiter.acquire("test", timeout=2.0)
        assert result is True

    @pytest.mark.asyncio
    async def test_acquire_timeout(self):
        """Test async acquire timeout."""
        config = RateLimitConfig(requests_per_minute=1, requests_per_session=1)
        limiter = RateLimiter(config)
        limiter.try_acquire("test")
        result = await limiter.acquire("test", timeout=0.2)
        assert result is False


class TestRateLimiterRefill:
    """Tests for token refill."""

    def test_tokens_refill_over_time(self):
        """Test tokens refill over time."""
        config = RateLimitConfig(requests_per_minute=60)
        limiter = RateLimiter(config)
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        time.sleep(0.1)
        status = limiter.get_status("test")
        assert status["available_tokens"] > 0

    def test_tokens_max_cap(self):
        """Test tokens capped at max."""
        config = RateLimitConfig(requests_per_minute=5)
        limiter = RateLimiter(config)
        time.sleep(0.1)
        status = limiter.get_status("test")
        assert status["available_tokens"] <= status["max_tokens"]


class TestRateLimiterReset:
    """Tests for reset functionality."""

    def test_reset_clears_tokens(self):
        """Test reset clears tokens."""
        config = RateLimitConfig(requests_per_minute=5)
        limiter = RateLimiter(config)
        for _ in range(5):
            limiter.try_acquire("test")
        limiter.reset("test")
        status = limiter.get_status("test")
        assert status["available_tokens"] == status["max_tokens"]

    def test_reset_clears_session_count(self):
        """Test reset clears session count."""
        config = RateLimitConfig(requests_per_minute=100, requests_per_session=5)
        limiter = RateLimiter(config)
        for _ in range(5):
            limiter.try_acquire("test")
        limiter.reset("test")
        status = limiter.get_status("test")
        assert status["session_count"] == 0


class TestRateLimiterStatus:
    """Tests for status retrieval."""

    def test_get_status_returns_dict(self):
        """Test status returns dict."""
        limiter = RateLimiter()
        status = limiter.get_status("test")
        assert "available_tokens" in status
        assert "max_tokens" in status
        assert "session_count" in status
        assert "session_limit" in status

    def test_status_reflects_usage(self):
        """Test status reflects usage."""
        config = RateLimitConfig(requests_per_minute=10)
        limiter = RateLimiter(config)
        limiter.try_acquire("test")
        limiter.try_acquire("test")
        status = limiter.get_status("test")
        assert status["available_tokens"] >= 7.9
        assert status["session_count"] == 2


class TestRateLimiterConcurrency:
    """Tests for concurrent access."""

    @pytest.mark.asyncio
    async def test_concurrent_acquisitions(self):
        """Test concurrent acquisitions are safe."""
        config = RateLimitConfig(requests_per_minute=100, requests_per_session=50)
        limiter = RateLimiter(config)

        async def acquire_and_count():
            success = limiter.try_acquire("test")
            return 1 if success else 0

        results = await asyncio.gather(*[acquire_and_count() for _ in range(20)])
        total = sum(results)
        assert total == 20


class TestRateLimiterPersistence:
    """Tests for SQLite persistence."""

    def test_persistence_across_instances(self):
        """Test state persists across instances."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            config = RateLimitConfig(
                requests_per_minute=5, requests_per_session=10, db_path=db_path
            )
            limiter1 = RateLimiter(config)
            limiter1.try_acquire("test")
            limiter1.try_acquire("test")
            limiter1.close()

            limiter2 = RateLimiter(config)
            status = limiter2.get_status("test")
            assert status["session_count"] == 2
            limiter2.close()
        finally:
            import os

            os.unlink(db_path)
