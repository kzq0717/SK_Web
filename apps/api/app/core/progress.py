"""
In-memory progress logs per record_id (convert / translate).
Survives for the lifetime of the process; polled by status APIs.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Dict, List

_lock = threading.Lock()
_logs: Dict[str, List[str]] = defaultdict(list)
_MAX_LINES = 200


def progress_clear(record_id: str) -> None:
    with _lock:
        _logs[record_id] = []


def progress_log(record_id: str, message: str) -> None:
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {message}"
    with _lock:
        buf = _logs[record_id]
        buf.append(line)
        if len(buf) > _MAX_LINES:
            del buf[: len(buf) - _MAX_LINES]


def progress_get(record_id: str) -> List[str]:
    with _lock:
        return list(_logs.get(record_id, []))
