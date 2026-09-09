"""
Daily rotating application logs.

Log directory: {STORAGE_ROOT}/logs or ./logs
File pattern: sk-platform-YYYY-MM-DD.log
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Optional

_INITIALIZED = False


def setup_logging(log_dir: Optional[str] = None, level: int = logging.INFO) -> Path:
    """
    Configure root logger once: console + daily file rotation.
    Returns the log directory path.
    """
    global _INITIALIZED
    if _INITIALIZED:
        return Path(log_dir or "./logs")

    if log_dir:
        base = Path(log_dir)
    else:
        try:
            from app.core.config import get_settings

            storage = Path(get_settings().STORAGE_ROOT)
            base = storage / "logs"
        except Exception:
            base = Path("./logs")

    base.mkdir(parents=True, exist_ok=True)
    log_file = base / "sk-platform.log"

    root = logging.getLogger()
    root.setLevel(level)

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console
    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, TimedRotatingFileHandler) for h in root.handlers):
        sh = logging.StreamHandler(sys.stdout)
        sh.setLevel(level)
        sh.setFormatter(fmt)
        root.addHandler(sh)

    # Daily file: sk-platform.log → sk-platform.log.YYYY-MM-DD
    if not any(isinstance(h, TimedRotatingFileHandler) for h in root.handlers):
        fh = TimedRotatingFileHandler(
            filename=str(log_file),
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
            utc=False,
        )
        fh.suffix = "%Y-%m-%d"
        fh.setLevel(level)
        fh.setFormatter(fmt)
        root.addHandler(fh)

    _INITIALIZED = True
    logging.getLogger(__name__).info("Logging initialized → %s (daily rotate, keep 30 days)", base)
    return base


def get_logger(name: str) -> logging.Logger:
    if not _INITIALIZED:
        setup_logging()
    return logging.getLogger(name)
