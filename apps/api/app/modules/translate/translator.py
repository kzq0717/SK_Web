"""
Translation backend with pluggable providers.

Priority:
  1. Google Cloud Translation API v2 (when GOOGLE_TRANSLATE_API_KEY is set)
  2. MyMemory free API (fallback, no key)

Configure via environment:
  TRANSLATE_PROVIDER=google|mymemory|auto   (default: auto)
  GOOGLE_TRANSLATE_API_KEY=...
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Iterable, List, Optional

logger = logging.getLogger(__name__)

# Chunk sizes
_GOOGLE_MAX_Q = 4500  # Google allows larger requests; keep moderate
_MYMEMORY_MAX_Q = 450

LANG_ALIASES = {
    "zh": "zh-CN",
    "zh-cn": "zh-CN",
    "zh-tw": "zh-TW",
    "cn": "zh-CN",
    "jp": "ja",
    "kr": "ko",
    "auto": "auto",
}

# Google uses ISO codes; map common aliases
_GOOGLE_LANG = {
    "zh-CN": "zh-CN",
    "zh-TW": "zh-TW",
    "zh": "zh-CN",
    "en": "en",
    "ja": "ja",
    "ko": "ko",
    "fr": "fr",
    "de": "de",
    "es": "es",
    "ru": "ru",
    "pt": "pt",
    "it": "it",
    "ar": "ar",
    "hi": "hi",
    "th": "th",
    "vi": "vi",
    "id": "id",
    "auto": None,  # omit source for auto-detect
}


def normalize_lang(code: str) -> str:
    c = (code or "auto").strip()
    lower = c.lower()
    return LANG_ALIASES.get(lower, c)


def _settings():
    from app.core.config import get_settings

    return get_settings()


def _provider_name() -> str:
    s = _settings()
    p = (getattr(s, "TRANSLATE_PROVIDER", None) or "auto").strip().lower()
    key = (getattr(s, "GOOGLE_TRANSLATE_API_KEY", None) or "").strip()
    if p == "google":
        return "google" if key else "mymemory"
    if p == "mymemory":
        return "mymemory"
    # auto
    return "google" if key else "mymemory"


def _google_lang(code: str) -> Optional[str]:
    n = normalize_lang(code)
    if n in _GOOGLE_LANG:
        return _GOOGLE_LANG[n]
    # pass through unknown codes (e.g. en, fr)
    if n.lower() in ("auto", "autodetect"):
        return None
    return n


def _google_translate(text: str, source: str, target: str) -> str:
    """
    Google Cloud Translation API v2 (Basic).
    https://cloud.google.com/translate/docs/reference/rest/v2/translate
    """
    if not text or not text.strip():
        return text

    s = _settings()
    api_key = (getattr(s, "GOOGLE_TRANSLATE_API_KEY", None) or "").strip()
    if not api_key:
        raise RuntimeError("GOOGLE_TRANSLATE_API_KEY is not configured")

    target_code = _google_lang(target) or "en"
    source_code = _google_lang(source)

    url = f"https://translation.googleapis.com/language/translate/v2?key={urllib.parse.quote(api_key)}"
    body: dict = {
        "q": text,
        "target": target_code,
        "format": "text",
    }
    if source_code:
        body["source"] = source_code

    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "SK-Platform/0.1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Google Translate HTTP {e.code}: {err_body}") from e

    translations = (
        (payload.get("data") or {}).get("translations")
        or []
    )
    if not translations:
        raise RuntimeError(f"Google Translate empty response: {payload}")
    return translations[0].get("translatedText") or text


def _mymemory_translate(text: str, source: str, target: str) -> str:
    if not text or not text.strip():
        return text
    src = "autodetect" if source in ("auto", "autodetect", None) else source
    pair = f"{src}|{target}"
    q = urllib.parse.quote(text[:_MYMEMORY_MAX_Q])
    url = f"https://api.mymemory.translated.net/get?q={q}&langpair={urllib.parse.quote(pair)}"
    req = urllib.request.Request(url, headers={"User-Agent": "SK-Platform/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    translated = (data.get("responseData") or {}).get("translatedText") or ""
    if "QUERY LENGTH LIMIT" in translated.upper():
        raise RuntimeError("translation provider query too long")
    return translated


def _translate_once(text: str, source: str, target: str, provider: str) -> str:
    if provider == "google":
        try:
            return _google_translate(text, source, target)
        except Exception as e:
            logger.warning("Google Translate failed, fallback MyMemory: %s", e)
            return _mymemory_translate(text, source, target)
    return _mymemory_translate(text, source, target)


def _iter_chunks(text: str, max_q: int) -> List[str]:
    """Split text into API-sized chunks, preferring paragraph boundaries."""
    text = text.replace("\r\n", "\n")
    if len(text) <= max_q:
        return [text] if text else []
    parts = re.split(r"(\n\n+)", text)
    chunks: List[str] = []
    buf = ""
    for part in parts:
        if len(buf) + len(part) <= max_q:
            buf += part
            continue
        if buf.strip():
            chunks.append(buf)
        if len(part) <= max_q:
            buf = part
        else:
            for i in range(0, len(part), max_q):
                chunks.append(part[i : i + max_q])
            buf = ""
    if buf:
        chunks.append(buf)
    return chunks


def translate_text(
    text: str,
    source_lang: str,
    target_lang: str,
    on_progress=None,
) -> str:
    """
    Translate a string. Splits long text into chunks.
    on_progress(done: int, total: int) optional callback.
    """
    source = normalize_lang(source_lang)
    target = normalize_lang(target_lang)
    if source == target and source != "auto":
        return text

    provider = _provider_name()
    max_q = _GOOGLE_MAX_Q if provider == "google" else _MYMEMORY_MAX_Q
    text = text.replace("\r\n", "\n")
    chunks = _iter_chunks(text, max_q)
    if not chunks:
        return text

    total = len(chunks)
    out: List[str] = []
    for i, chunk in enumerate(chunks):
        if not chunk.strip():
            out.append(chunk)
        else:
            try:
                out.append(_translate_once(chunk, source, target, provider))
            except Exception as e:
                logger.warning("translate chunk %s/%s failed: %s", i + 1, total, e)
                out.append(chunk)
            time.sleep(0.04 if provider == "google" else 0.12)
        if on_progress and ((i + 1) % 5 == 0 or i + 1 == total):
            try:
                on_progress(i + 1, total)
            except Exception:
                pass
    return "".join(out)


def translate_segments(
    segments: Iterable[str],
    source_lang: str,
    target_lang: str,
) -> List[str]:
    provider = _provider_name()
    results: List[str] = []
    for seg in segments:
        if not seg or not seg.strip():
            results.append(seg)
            continue
        if re.fullmatch(r"[\d\s\.\,\%\-\+\¥\$€]+", seg):
            results.append(seg)
            continue
        if re.fullmatch(r"https?://\S+", seg.strip()):
            results.append(seg)
            continue
        results.append(translate_text(seg, source_lang, target_lang))
        time.sleep(0.03 if provider == "google" else 0.12)
    return results


def get_active_provider() -> str:
    """Expose current provider for status / debugging."""
    return _provider_name()
