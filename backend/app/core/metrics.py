from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class _RequestSample:
    timestamp: float
    duration_ms: float
    status_code: int
    path: str


class MetricsCollector:
    """In-memory API performance & health metrics (no PII or payloads stored)."""

    def __init__(self, max_samples: int = 5000) -> None:
        self._lock = threading.Lock()
        self._started_at = datetime.now(timezone.utc)
        self._total_requests = 0
        self._server_errors = 0
        self._client_errors = 0
        self._total_duration_ms = 0.0
        self._max_duration_ms = 0.0
        self._samples: deque[_RequestSample] = deque(maxlen=max_samples)

    def record(self, path: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._total_requests += 1
            self._total_duration_ms += duration_ms
            if duration_ms > self._max_duration_ms:
                self._max_duration_ms = duration_ms
            if status_code >= 500:
                self._server_errors += 1
            elif status_code >= 400:
                self._client_errors += 1
            self._samples.append(
                _RequestSample(
                    timestamp=time.time(),
                    duration_ms=duration_ms,
                    status_code=status_code,
                    path=path,
                )
            )

    def snapshot(self) -> dict[str, object]:
        now = time.time()
        with self._lock:
            uptime_seconds = int((datetime.now(timezone.utc) - self._started_at).total_seconds())
            avg_ms = (
                round(self._total_duration_ms / self._total_requests, 2)
                if self._total_requests
                else 0.0
            )
            error_rate = (
                round((self._server_errors / self._total_requests) * 100, 2)
                if self._total_requests
                else 0.0
            )
            # 12 two-hour buckets across the last 24h
            buckets: list[dict[str, object]] = []
            for idx in range(11, -1, -1):
                end = now - idx * 7200
                start = end - 7200
                bucket_samples = [s for s in self._samples if start <= s.timestamp < end]
                buckets.append({
                    "label": datetime.fromtimestamp(end, tz=timezone.utc).strftime("%H:%M"),
                    "requests": len(bucket_samples),
                    "errors": sum(1 for s in bucket_samples if s.status_code >= 500),
                })
            return {
                "total_requests": self._total_requests,
                "average_response_ms": avg_ms,
                "max_response_ms": round(self._max_duration_ms, 2),
                "server_errors": self._server_errors,
                "client_errors": self._client_errors,
                "error_rate_percent": error_rate,
                "uptime_seconds": uptime_seconds,
                "started_at": self._started_at.isoformat(),
                "traffic_buckets": buckets,
            }


metrics_collector = MetricsCollector()
