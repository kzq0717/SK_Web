"""
Translation backend with pluggable providers.
Default: MyMemory free API (no key). Replace with DeepL / Azure / local model in production.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from typing import Iterable, List, Optional

logger = logging.getLogger(__name__)

# MyMemory practical query length limit
_MAX_Q = 450

LANG_ALIASES = {
    "zh": "zh-CN",
    "zh-cn": "zh-CN",
    "zh-tw": "zh-TW",
    "cn": "zh-CN",
    "jp": "ja",
    "kr": "ko",
    "auto": "auto",
}


def normalize_lang(code: str) -> str:
    c = (code or "auto").strip().lower()
    return LANG_ALIASES.get(c, code)


def _mymemory_translate(text: str, source: str, target: str) -> str:
    if not text or not text.strip():
        return text
    src = "autodetect" if source in ("auto", "autodetect") else source
    pair = f"{src}|{target}"
    q = urllib.parse.quote(text[:_MAX_Q])
    url = f"https://api.mymemory.translated.net/get?q={q}&langpair={urllib.parse.quote(pair)}"
    req = urllib.request.Request(url, headers={"User-Agent": "SK-Platform/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    translated = (data.get("responseData") or {}).get("translatedText") or ""
    # MyMemory sometimes echoes QUERY LENGTH LIMIT MESSAGE
    if "QUERY LENGTH LIMIT" in translated.upper():
        raise RuntimeError("translation provider query too long")
    return translated


def translate_text(text: str, source_lang: str, target_lang: str) -> str:
    """Translate a single string. Splits long text into chunks."""
    source = normalize_lang(source_lang)
    target = normalize_lang(target_lang)
    if source == target and source != "auto":
        return text

    text = text.replace("\r\n", "\n")
    if len(text) <= _MAX_Q:
        try:
            return _mymemory_translate(text, source, target)
        except Exception as e:
            logger.warning("translate chunk failed: %s", e)
            return text

    # Split by paragraphs / sentences
    parts = re.split(r"(\n\n+)", text)
    out: List[str] = []
    buf = ""
    for part in parts:
        if len(buf) + len(part) <= _MAX_Q:
            buf += part
            continue
        if buf.strip():
            try:
                out.append(_mymemory_translate(buf, source, target))
            except Exception:
                out.append(buf)
            time.sleep(0.15)
        if len(part) <= _MAX_Q:
            buf = part
        else:
            # hard split
            for i in range(0, len(part), _MAX_Q):
                chunk = part[i : i + _MAX_Q]
                try:
                    out.append(_mymemory_translate(chunk, source, target))
                except Exception:
                    out.append(chunk)
                time.sleep(0.15)
            buf = ""
    if buf:
        try:
            out.append(_mymemory_translate(buf, source, target))
        except Exception:
            out.append(buf)
    return "".join(out)


def translate_segments(
    segments: Iterable[str],
    source_lang: str,
    target_lang: str,
) -> List[str]:
    results: List[str] = []
    for seg in segments:
        if not seg or not seg.strip():
            results.append(seg)
            continue
        # Skip pure numbers / URLs
        if re.fullmatch(r"[\d\s\.\,\%\-\+\¥\$€]+", seg):
            results.append(seg)
            continue
        if re.fullmatch(r"https?://\S+", seg.strip()):
            results.append(seg)
            continue
        results.append(translate_text(seg, source_lang, target_lang))
        time.sleep(0.12)
    return results
