"""
Translation backend with pluggable providers.

Priority (TRANSLATE_PROVIDER=auto):
  1. Google Cloud Translation API v2 — when GOOGLE_TRANSLATE_API_KEY is set
  2. LibreTranslate public instances (free, no key)
  3. Lingva (free Google frontend mirrors)
  4. MyMemory (free, strict rate limits)

Configure:
  TRANSLATE_PROVIDER=auto|google|libre|lingva|mymemory
  GOOGLE_TRANSLATE_API_KEY=
  LIBRETRANSLATE_URL=   # optional self-hosted, e.g. http://localhost:5000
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

_GOOGLE_MAX_Q = 4500
_FREE_MAX_Q = 500  # safer for free endpoints

LANG_ALIASES = {
    "zh": "zh-CN",
    "zh-cn": "zh-CN",
    "zh-tw": "zh-TW",
    "cn": "zh-CN",
    "jp": "ja",
    "kr": "ko",
    "auto": "auto",
}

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
    "auto": None,
}

# LibreTranslate uses short codes
_LIBRE_LANG = {
    "zh-CN": "zh",
    "zh-TW": "zt",
    "zh": "zh",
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
    "auto": "auto",
}

# Public LibreTranslate instances (best-effort; may be rate-limited)
_LIBRE_URLS = [
    "https://libretranslate.com",
    "https://translate.argosopentech.com",
    "https://translate.terraprint.co",
]

# Lingva instances (Google Translate frontends)
_LINGVA_URLS = [
    "https://lingva.ml",
    "https://lingva.garudalinux.org",
    "https://translate.plausibility.cloud",
]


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
    if p in ("google", "libre", "lingva", "mymemory"):
        if p == "google" and not key:
            return "chain"
        return p
    # auto
    if key:
        return "google"
    return "chain"  # free cascade: libre → lingva → mymemory


def _google_lang(code: str) -> Optional[str]:
    n = normalize_lang(code)
    if n in _GOOGLE_LANG:
        return _GOOGLE_LANG[n]
    if n.lower() in ("auto", "autodetect"):
        return None
    return n


def _libre_lang(code: str) -> str:
    n = normalize_lang(code)
    return _LIBRE_LANG.get(n, n.split("-")[0].lower() if n != "auto" else "auto")


def _http_json(
    url: str,
    method: str = "GET",
    body: Optional[dict] = None,
    timeout: int = 25,
) -> dict:
    data = None
    headers = {"User-Agent": "SK-Platform/0.2", "Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _google_translate(text: str, source: str, target: str) -> str:
    if not text or not text.strip():
        return text
    s = _settings()
    api_key = (getattr(s, "GOOGLE_TRANSLATE_API_KEY", None) or "").strip()
    if not api_key:
        raise RuntimeError("GOOGLE_TRANSLATE_API_KEY is not configured")

    target_code = _google_lang(target) or "en"
    source_code = _google_lang(source)
    url = f"https://translation.googleapis.com/language/translate/v2?key={urllib.parse.quote(api_key)}"
    body: dict = {"q": text, "target": target_code, "format": "text"}
    if source_code:
        body["source"] = source_code
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "SK-Platform/0.2",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Google Translate HTTP {e.code}: {err_body}") from e

    translations = (payload.get("data") or {}).get("translations") or []
    if not translations:
        raise RuntimeError(f"Google Translate empty response: {payload}")
    return translations[0].get("translatedText") or text


def _mymemory_translate(text: str, source: str, target: str) -> str:
    if not text or not text.strip():
        return text
    src = "autodetect" if source in ("auto", "autodetect", None) else source
    # MyMemory prefers zh-CN style
    tgt = target
    pair = f"{src}|{tgt}"
    q = urllib.parse.quote(text[:_FREE_MAX_Q])
    url = f"https://api.mymemory.translated.net/get?q={q}&langpair={urllib.parse.quote(pair)}"
    req = urllib.request.Request(url, headers={"User-Agent": "SK-Platform/0.2"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="ignore"))
    status = data.get("responseStatus")
    translated = (data.get("responseData") or {}).get("translatedText") or ""
    if status and int(status) != 200:
        raise RuntimeError(f"MyMemory status {status}: {translated[:120]}")
    if "QUERY LENGTH LIMIT" in translated.upper():
        raise RuntimeError("MyMemory query too long")
    if "MYMEMORY WARNING" in translated.upper():
        raise RuntimeError("MyMemory rate limited")
    return translated


def _libre_translate(text: str, source: str, target: str) -> str:
    if not text or not text.strip():
        return text
    s = _settings()
    custom = (getattr(s, "LIBRETRANSLATE_URL", None) or "").strip().rstrip("/")
    urls = [custom] if custom else list(_LIBRE_URLS)
    src = _libre_lang(source)
    tgt = _libre_lang(target)
    if tgt == "auto":
        tgt = "en"
    last_err: Optional[Exception] = None
    for base in urls:
        if not base:
            continue
        try:
            payload = _http_json(
                f"{base}/translate",
                method="POST",
                body={
                    "q": text[:2000],
                    "source": src if src != "auto" else "auto",
                    "target": tgt,
                    "format": "text",
                },
                timeout=30,
            )
            out = payload.get("translatedText") or ""
            if out.strip():
                return out
        except Exception as e:
            last_err = e
            logger.debug("LibreTranslate %s failed: %s", base, e)
            continue
    raise RuntimeError(f"LibreTranslate failed: {last_err}")


def _lingva_translate(text: str, source: str, target: str) -> str:
    """Lingva: free Google Translate frontend API."""
    if not text or not text.strip():
        return text
    src = _libre_lang(source)
    tgt = _libre_lang(target)
    if src == "auto":
        src = "auto"
    if tgt == "auto":
        tgt = "zh"
    # Lingva uses path-encoded text
    encoded = urllib.parse.quote(text[:1500], safe="")
    last_err: Optional[Exception] = None
    for base in _LINGVA_URLS:
        try:
            url = f"{base}/api/v1/{src}/{tgt}/{encoded}"
            payload = _http_json(url, method="GET", timeout=25)
            out = payload.get("translation") or payload.get("text") or ""
            if out.strip():
                return out
        except Exception as e:
            last_err = e
            logger.debug("Lingva %s failed: %s", base, e)
            continue
    raise RuntimeError(f"Lingva failed: {last_err}")


def _looks_translated(original: str, result: str, target: str) -> bool:
    """Heuristic: for zh targets, expect some CJK; otherwise accept non-identical."""
    if not result or not result.strip():
        return False
    o = original.strip()
    r = result.strip()
    if r == o and len(o) > 12:
        # identical long text → likely failed (unless pure technical tokens)
        if re.fullmatch(r"[\w\d\s\.\-_/:+]+", o):
            return True  # technical string may stay English
        return False
    tl = (target or "").lower()
    if tl.startswith("zh"):
        # prefer presence of CJK, but short technical lines may stay Latin
        if len(o) <= 20 and re.fullmatch(r"[\w\d\s\.\-_/:+%]+", o):
            return True
        return bool(re.search(r"[\u4e00-\u9fff]", r)) or r != o
    return True


def _translate_once(text: str, source: str, target: str, provider: str) -> str:
    """
    Translate with provider chain. On free tier, try libre → lingva → mymemory.
    """
    errors: list[str] = []

    def try_call(name: str, fn) -> Optional[str]:
        try:
            out = fn(text, source, target)
            if out and out.strip():
                if _looks_translated(text, out, target):
                    return out
                errors.append(f"{name}: returned same/untranslated")
            return None
        except Exception as e:
            errors.append(f"{name}: {e}")
            logger.info("provider %s failed: %s", name, e)
            return None

    if provider == "google":
        out = try_call("google", _google_translate)
        if out:
            return out
        # fall through to free chain
        provider = "chain"

    if provider == "libre":
        out = try_call("libre", _libre_translate)
        if out:
            return out
        raise RuntimeError("; ".join(errors) or "libre failed")

    if provider == "lingva":
        out = try_call("lingva", _lingva_translate)
        if out:
            return out
        raise RuntimeError("; ".join(errors) or "lingva failed")

    if provider == "mymemory":
        out = try_call("mymemory", _mymemory_translate)
        if out:
            return out
        raise RuntimeError("; ".join(errors) or "mymemory failed")

    # chain (default free path)
    if provider == "google" or True:
        # if google key exists and we already tried, still try free
        key = (getattr(_settings(), "GOOGLE_TRANSLATE_API_KEY", None) or "").strip()
        if key and provider == "chain":
            pass  # already handled when provider was google

    # MyMemory first among free (often OK for en→zh until rate-limited),
    # then LibreTranslate, then Lingva mirrors.
    for name, fn in (
        ("mymemory", _mymemory_translate),
        ("libre", _libre_translate),
        ("lingva", _lingva_translate),
    ):
        out = try_call(name, fn)
        if out:
            return out
        time.sleep(0.25)

    raise RuntimeError("all free providers failed: " + "; ".join(errors[:5]))


def _iter_chunks(text: str, max_q: int) -> List[str]:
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
    source = normalize_lang(source_lang)
    target = normalize_lang(target_lang)
    if source == target and source != "auto":
        return text

    provider = _provider_name()
    max_q = _GOOGLE_MAX_Q if provider == "google" else _FREE_MAX_Q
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
            # free endpoints need spacing to avoid bans
            time.sleep(0.05 if provider == "google" else 0.18)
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
        time.sleep(0.08)
    return results


def get_active_provider() -> str:
    return _provider_name()
