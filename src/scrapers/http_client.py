"""
Resilient HTTP Client for PSXpert Scrapers (Issue #8).
Provides retries, exponential backoff with jitter, per-domain rate limiting,
HTTP 429/5xx handling, and structured JSONL failure logging for replay.
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}


class ResilientHTTPClient:
    """Thread-safe HTTP client with retries, exponential backoff, rate limiting, and failure logs."""

    def __init__(
        self,
        max_retries: int = 4,
        base_backoff: float = 1.0,
        max_backoff: float = 30.0,
        min_domain_interval: float = 0.35,
        timeout: int = 15,
        failure_log_path: str = "logs/scraper_failures.jsonl",
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.max_retries = max_retries
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff
        self.min_domain_interval = min_domain_interval
        self.timeout = timeout
        self.failure_log_path = Path(failure_log_path)
        self.failure_log_path.parent.mkdir(parents=True, exist_ok=True)

        self.session = requests.Session()
        self.session.headers.update(headers or DEFAULT_HEADERS)

        self._lock = threading.Lock()
        self._last_request_by_domain: Dict[str, float] = {}
        self.stats = {"requests": 0, "success": 0, "retries": 0, "failures": 0}

    def _throttle(self, url: str) -> None:
        domain = urlparse(url).netloc.lower()
        with self._lock:
            now = time.monotonic()
            last = self._last_request_by_domain.get(domain, 0.0)
            wait = self.min_domain_interval - (now - last)
            if wait > 0:
                time.sleep(wait)
            self._last_request_by_domain[domain] = time.monotonic()

    def _log_failure(
        self,
        url: str,
        reason: str,
        status_code: Optional[int] = None,
        attempts: int = 0,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "url": url,
            "status_code": status_code,
            "attempts": attempts,
            "reason": reason,
            "context": context or {},
        }
        with self._lock:
            self.stats["failures"] += 1
            try:
                with self.failure_log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            except OSError as exc:
                logger.warning("Could not write failure log %s: %s", self.failure_log_path, exc)

    def get(
        self,
        url: str,
        timeout: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[requests.Response]:
        """Executes HTTP GET with exponential backoff + jitter; returns Response or None."""
        eff_timeout = timeout or self.timeout
        last_status: Optional[int] = None
        last_error: str = "Unknown error"

        for attempt in range(1, self.max_retries + 1):
            self._throttle(url)
            with self._lock:
                self.stats["requests"] += 1

            try:
                resp = self.session.get(url, timeout=eff_timeout)
                last_status = resp.status_code

                if resp.status_code == 200:
                    with self._lock:
                        self.stats["success"] += 1
                    return resp

                if resp.status_code not in RETRYABLE_STATUS_CODES:
                    last_error = f"HTTP {resp.status_code}"
                    break

                # Respect Retry-After header on 429/503 if numeric
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    delay = min(float(retry_after), self.max_backoff)
                else:
                    delay = min(self.base_backoff * (2 ** (attempt - 1)), self.max_backoff)
                delay += random.uniform(0.0, 0.35 * delay)
                last_error = f"Retryable HTTP {resp.status_code}"

            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                delay = min(self.base_backoff * (2 ** (attempt - 1)), self.max_backoff)
                delay += random.uniform(0.0, 0.35 * delay)

            if attempt < self.max_retries:
                with self._lock:
                    self.stats["retries"] += 1
                time.sleep(delay)

        self._log_failure(
            url=url,
            reason=last_error,
            status_code=last_status,
            attempts=self.max_retries,
            context=context,
        )
        return None
