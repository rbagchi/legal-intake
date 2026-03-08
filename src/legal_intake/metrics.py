"""Performance metrics collection for production monitoring."""

import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass
class MetricBucket:
    """Container for timing metrics."""

    count: int = 0
    total_ms: float = 0.0
    min_ms: float = float("inf")
    max_ms: float = 0.0


class MetricsCollector:
    """Collects and aggregates performance metrics."""

    def __init__(self) -> None:
        self._buckets: dict[str, MetricBucket] = defaultdict(MetricBucket)
        self._counters: dict[str, int] = defaultdict(int)

    def record_timing(self, name: str, duration_ms: float) -> None:
        """Record a timing metric.

        Args:
            name: Metric name
            duration_ms: Duration in milliseconds
        """
        bucket = self._buckets[name]
        bucket.count += 1
        bucket.total_ms += duration_ms
        bucket.min_ms = min(bucket.min_ms, duration_ms)
        bucket.max_ms = max(bucket.max_ms, duration_ms)

    def increment_counter(self, name: str, value: int = 1) -> None:
        """Increment a counter metric.

        Args:
            name: Counter name
            value: Amount to increment
        """
        self._counters[name] += value

    def get_stats(self, name: str) -> dict[str, Any] | None:
        """Get statistics for a metric.

        Args:
            name: Metric name

        Returns:
            Dict with count, avg, min, max, p95, p99 or None if not found
        """
        if name not in self._buckets:
            return None

        bucket = self._buckets[name]
        avg = bucket.total_ms / bucket.count if bucket.count > 0 else 0

        return {
            "count": bucket.count,
            "avg_ms": round(avg, 2),
            "min_ms": round(bucket.min_ms, 2),
            "max_ms": round(bucket.max_ms, 2),
            "total_ms": round(bucket.total_ms, 2),
        }

    def get_all_stats(self) -> dict[str, dict[str, Any]]:
        """Get all metric statistics.

        Returns:
            Dict mapping metric names to their stats
        """
        return {name: self.get_stats(name) for name in self._buckets}

    def get_counter(self, name: str) -> int:
        """Get counter value.

        Args:
            name: Counter name

        Returns:
            Counter value
        """
        return self._counters.get(name, 0)

    def get_all_counters(self) -> dict[str, int]:
        """Get all counter values.

        Returns:
            Dict mapping counter names to values
        """
        return dict(self._counters)

    def reset(self) -> None:
        """Reset all metrics."""
        self._buckets.clear()
        self._counters.clear()


_metrics = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector.

    Returns:
        MetricsCollector instance
    """
    return _metrics


class Timer:
    """Context manager for timing code blocks.

    Usage:
        with Timer("operation_name"):
            # code to time
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self.start_time = 0.0

    def __enter__(self) -> "Timer":
        self.start_time = time.perf_counter()
        return self

    def __exit__(self, *args: Any) -> None:
        duration_ms = (time.perf_counter() - self.start_time) * 1000
        _metrics.record_timing(self.name, duration_ms)
