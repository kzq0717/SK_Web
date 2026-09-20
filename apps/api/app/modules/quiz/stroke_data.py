"""Chinese character stroke-order data (hanzi-writer-data compatible)."""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Sequence

_CACHE: dict[str, dict[str, Any] | None] = {}
_CDNS = [
    "https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0.1/{char}.json",
    "https://unpkg.com/hanzi-writer-data@2.0.1/{char}.json",
]



def _cache_dir() -> Path:
    # prefer apps/api/storage when running from api cwd
    for cand in (Path("storage"), Path(__file__).resolve().parents[3] / "storage", Path("./storage")):
        try:
            d = cand / "stroke_cache"
            d.mkdir(parents=True, exist_ok=True)
            return d
        except Exception:
            continue
    d = Path("/tmp/sk_stroke_cache")
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_stroke_data(char: str) -> dict[str, Any] | None:
    """Return {strokes: [svgPath, ...], medians: ...} or None if unavailable."""
    if not char or len(char) != 1:
        return None
    if char in _CACHE:
        return _CACHE[char]

    cache_file = _cache_dir() / f"{ord(char):x}.json"
    if cache_file.is_file():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            _CACHE[char] = data
            return data
        except Exception:
            pass

    quoted = urllib.parse.quote(char)
    for tmpl in _CDNS:
        url = tmpl.format(char=quoted)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SK-Platform/1.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            if isinstance(data, dict) and (data.get("strokes") or data.get("medians")):
                cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                _CACHE[char] = data
                return data
        except Exception:
            continue
    _CACHE[char] = None
    return None


def stroke_count(char: str) -> int:
    data = get_stroke_data(char)
    if not data:
        return 0
    return len(data.get("strokes") or [])


def get_chars_stroke_data(chars: Sequence[str]) -> dict[str, dict[str, Any] | None]:
    """Batch fetch stroke data for multiple unique characters."""
    result: dict[str, dict[str, Any] | None] = {}
    for ch in chars:
        if ch and len(ch) == 1 and ch not in result:
            result[ch] = get_stroke_data(ch)
    return result


# --- SVG path → polyline points (hanzi-writer 1024x1024 viewBox) ---

_TOKEN = re.compile(
    r"([MLQCZmlqcz])|(-?\d*\.?\d+(?:e[-+]?\d+)?)",
    re.I,
)


def _tokenize(path: str) -> list[str]:
    return [m.group(0) for m in _TOKEN.finditer(path) if m.group(0)]


def svg_path_to_points(path: str, samples_per_curve: int = 8) -> list[tuple[float, float]]:
    """Approximate SVG path as list of points in 1024x1024 hanzi coords."""
    tokens = _tokenize(path)
    i = 0
    cmd = "M"
    cx = cy = 0.0
    start = (0.0, 0.0)
    pts: list[tuple[float, float]] = []

    def num() -> float:
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def cubic(x0, y0, x1, y1, x2, y2, x3, y3, n=samples_per_curve):
        out = []
        for s in range(1, n + 1):
            t = s / n
            u = 1 - t
            x = u**3 * x0 + 3 * u**2 * t * x1 + 3 * u * t**2 * x2 + t**3 * x3
            y = u**3 * y0 + 3 * u**2 * t * y1 + 3 * u * t**2 * y2 + t**3 * y3
            out.append((x, y))
        return out

    def quad(x0, y0, x1, y1, x2, y2, n=samples_per_curve):
        out = []
        for s in range(1, n + 1):
            t = s / n
            u = 1 - t
            x = u**2 * x0 + 2 * u * t * x1 + t**2 * x2
            y = u**2 * y0 + 2 * u * t * y1 + t**2 * y2
            out.append((x, y))
        return out

    while i < len(tokens):
        t = tokens[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in ("Z", "z"):
                pts.append(start)
                cx, cy = start
            continue
        # numbers for current command
        if cmd in ("M", "m"):
            x, y = num(), num()
            if cmd == "m":
                x += cx
                y += cy
            cx, cy = x, y
            start = (cx, cy)
            pts.append((cx, cy))
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x, y = num(), num()
            if cmd == "l":
                x += cx
                y += cy
            cx, cy = x, y
            pts.append((cx, cy))
        elif cmd in ("Q", "q"):
            x1, y1, x, y = num(), num(), num(), num()
            if cmd == "q":
                x1 += cx
                y1 += cy
                x += cx
                y += cy
            pts.extend(quad(cx, cy, x1, y1, x, y))
            cx, cy = x, y
        elif cmd in ("C", "c"):
            x1, y1, x2, y2, x, y = num(), num(), num(), num(), num(), num()
            if cmd == "c":
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
                x += cx
                y += cy
            pts.extend(cubic(cx, cy, x1, y1, x2, y2, x, y))
            cx, cy = x, y
        else:
            # skip unknown number
            i += 1
    return pts
