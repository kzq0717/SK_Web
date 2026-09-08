"""
Layout-preserving translation.

Strategy:
  1. Prefer HTML intermediate (tags kept; only text nodes translated)
  2. Markdown: protect code fences / inline code, translate remaining text blocks
  3. Plain text: paragraph-level translation
  4. Rebuild target via pandoc when needed (docx / pdf)
"""

from __future__ import annotations

import logging
import re
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from bs4 import BeautifulSoup, NavigableString

from app.modules.translate.translator import translate_segments, translate_text

logger = logging.getLogger(__name__)

# Tags whose text content should not be translated
_SKIP_TAGS = {
    "script",
    "style",
    "code",
    "pre",
    "kbd",
    "samp",
    "var",
    "svg",
    "math",
}


def _run(cmd: list[str], timeout: int = 120) -> Tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return p.returncode, p.stdout or "", p.stderr or ""
    except Exception as e:
        return -1, "", str(e)


def file_to_html(src: Path, source_format: str) -> str:
    """Best-effort conversion to HTML while keeping structure."""
    fmt = source_format.lower()
    if fmt in ("html", "htm"):
        return src.read_text(encoding="utf-8", errors="ignore")

    if fmt in ("markdown", "md", "txt"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "markdown" if fmt != "txt" else "markdown",
             "-t", "html", "--standalone", "--wrap=none"],
            timeout=90,
        )
        if code == 0 and out.strip():
            return out
        # wrap plain
        text = src.read_text(encoding="utf-8", errors="ignore")
        paras = "".join(f"<p>{_esc(p)}</p>\n" for p in text.split("\n\n"))
        return f"<html><body>{paras}</body></html>"

    if fmt in ("docx", "doc"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "docx", "-t", "html", "--standalone", "--wrap=none"],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out
        raise RuntimeError(f"docx→html failed: {err[:400]}")

    if fmt == "pdf":
        # Reuse convert module layout path when possible
        try:
            from app.modules.convert.converter import pdf_to_intermediate

            content, kind, _, _ = pdf_to_intermediate(src, target_format="html")
            if kind == "html":
                return content
            # markdown → html
            with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as t:
                t.write(content)
                tpath = Path(t.name)
            try:
                code, out, err = _run(
                    ["pandoc", str(tpath), "-f", "markdown", "-t", "html", "--standalone"],
                    timeout=90,
                )
                if code == 0:
                    return out
            finally:
                tpath.unlink(missing_ok=True)
            return f"<html><body><pre>{_esc(content)}</pre></body></html>"
        except Exception as e:
            raise RuntimeError(f"pdf→html failed: {e}") from e

    raise RuntimeError(f"unsupported format for layout translate: {fmt}")


def _esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def translate_html(html: str, source_lang: str, target_lang: str) -> str:
    """
    Translate visible text nodes in HTML; preserve tags, attributes, order.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Collect translatable strings (unique order-preserving for batching)
    nodes: List[NavigableString] = []
    texts: List[str] = []

    for el in soup.descendants:
        if not isinstance(el, NavigableString):
            continue
        parent = el.parent
        if parent and parent.name and parent.name.lower() in _SKIP_TAGS:
            continue
        raw = str(el)
        if not raw or not raw.strip():
            continue
        # Keep pure whitespace nodes
        if not raw.strip():
            continue
        nodes.append(el)
        texts.append(raw)

    if not texts:
        return html

    # Translate in smaller batches of joined paragraphs would mess spacing;
    # translate each text node (MyMemory rate limits → sequential with delay inside translator)
    translated = translate_segments(texts, source_lang, target_lang)

    for node, new_text in zip(nodes, translated):
        # Preserve leading/trailing whitespace from original node
        orig = str(node)
        lead = orig[: len(orig) - len(orig.lstrip())]
        trail = orig[len(orig.rstrip()) :]
        core = new_text.strip() if new_text else ""
        node.replace_with(lead + core + trail)

    return str(soup)


def translate_markdown(md: str, source_lang: str, target_lang: str) -> str:
    """Protect fenced code / inline code, translate the rest by blocks."""
    fences: List[str] = []

    def _store_fence(m: re.Match) -> str:
        fences.append(m.group(0))
        return f"@@FENCE{len(fences)-1}@@"

    protected = re.sub(r"```[\s\S]*?```", _store_fence, md)
    protected = re.sub(r"`[^`\n]+`", _store_fence, protected)

    # Split into blocks by blank lines
    blocks = re.split(r"(\n\s*\n)", protected)
    out_blocks: List[str] = []
    for block in blocks:
        if re.fullmatch(r"\n\s*\n", block or ""):
            out_blocks.append(block)
            continue
        if not block.strip():
            out_blocks.append(block)
            continue
        # Headings: keep # markers
        m = re.match(r"^(#{1,6}\s+)(.*)$", block.strip(), re.DOTALL)
        if m:
            prefix, body = m.group(1), m.group(2)
            out_blocks.append(prefix + translate_text(body, source_lang, target_lang))
            continue
        # List items
        if re.match(r"^(\s*[-*+]|\s*\d+\.)\s+", block):
            lines = block.split("\n")
            new_lines = []
            for line in lines:
                lm = re.match(r"^(\s*(?:[-*+]|\d+\.)\s+)(.*)$", line)
                if lm:
                    new_lines.append(lm.group(1) + translate_text(lm.group(2), source_lang, target_lang))
                else:
                    new_lines.append(translate_text(line, source_lang, target_lang) if line.strip() else line)
            out_blocks.append("\n".join(new_lines))
            continue
        out_blocks.append(translate_text(block, source_lang, target_lang))

    result = "".join(out_blocks)
    for i, fence in enumerate(fences):
        result = result.replace(f"@@FENCE{i}@@", fence)
    return result


def html_to_target(html: str, target_format: str, output_path: Path) -> Path:
    target_format = target_format.lower()
    if target_format in ("html", "htm"):
        if output_path.suffix.lower() not in (".html", ".htm"):
            output_path = output_path.with_suffix(".html")
        if "<html" not in html.lower():
            html = f"<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>{html}</body></html>"
        output_path.write_text(html, encoding="utf-8")
        return output_path

    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as t:
        t.write(html)
        tpath = Path(t.name)

    try:
        if target_format in ("markdown", "md"):
            out = output_path.with_suffix(".md")
            code, stdout, err = _run(
                ["pandoc", str(tpath), "-f", "html", "-t", "markdown", "--wrap=none", "-o", str(out)],
                timeout=90,
            )
            if code != 0:
                raise RuntimeError(err[:400])
            return out

        if target_format == "txt":
            out = output_path.with_suffix(".txt")
            code, stdout, err = _run(
                ["pandoc", str(tpath), "-f", "html", "-t", "plain", "-o", str(out)],
                timeout=90,
            )
            if code != 0:
                # fallback strip tags
                text = BeautifulSoup(html, "html.parser").get_text("\n")
                out.write_text(text, encoding="utf-8")
            return out

        if target_format == "docx":
            out = output_path.with_suffix(".docx")
            code, _, err = _run(
                ["pandoc", str(tpath), "-f", "html", "-t", "docx", "-o", str(out)],
                timeout=120,
            )
            if code != 0:
                raise RuntimeError(f"html→docx failed: {err[:400]}")
            return out

        if target_format == "pdf":
            out = output_path.with_suffix(".pdf")
            engine = None
            for e in ("lualatex", "xelatex", "pdflatex"):
                if _run(["which", e], timeout=5)[0] == 0:
                    engine = e
                    break
            cmd = ["pandoc", str(tpath), "-f", "html", "-t", "pdf", "-o", str(out)]
            if engine:
                cmd += [f"--pdf-engine={engine}"]
            code, _, err = _run(cmd, timeout=180)
            if code != 0:
                # fallback html
                logger.warning("pdf export failed, fallback html: %s", err[:200])
                return html_to_target(html, "html", output_path)
            return out

        # default markdown
        return html_to_target(html, "markdown", output_path)
    finally:
        tpath.unlink(missing_ok=True)


def translate_file_preserve_layout(
    src: Path,
    source_format: str,
    source_lang: str,
    target_lang: str,
    target_format: str,
    output_dir: Path,
    base_name: str,
) -> Tuple[Path, str]:
    """
    Full layout-preserving translation pipeline.

    Returns:
        (result_path, preview_text)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    html = file_to_html(src, source_format)
    translated_html = translate_html(html, source_lang, target_lang)

    # Preview as plain-ish text
    preview = BeautifulSoup(translated_html, "html.parser").get_text("\n")
    preview = re.sub(r"\n{3,}", "\n\n", preview).strip()[:8000]

    provisional = output_dir / f"{base_name}_translated"
    result = html_to_target(translated_html, target_format, provisional)
    return result, preview
