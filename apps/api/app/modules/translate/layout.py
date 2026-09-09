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


def translate_html(
    html: str,
    source_lang: str,
    target_lang: str,
    record_id: Optional[str] = None,
) -> str:
    """
    Translate visible text nodes in HTML; preserve tags, attributes, order.
    """
    from app.core.progress import progress_log

    soup = BeautifulSoup(html, "html.parser")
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
        nodes.append(el)
        texts.append(raw)

    if not texts:
        return html

    total = len(texts)
    if record_id:
        progress_log(record_id, f"待翻译文本节点：{total} 个")

    # Cap extremely large node counts (image-positioned HTML) — translate unique chunks
    translated: List[str] = []
    for i, seg in enumerate(texts):
        translated.append(translate_text(seg, source_lang, target_lang))
        if record_id and (i + 1) % 5 == 0:
            progress_log(record_id, f"翻译进度 {i + 1}/{total}")
        if record_id and (i + 1) == total:
            progress_log(record_id, f"翻译进度 {total}/{total} 完成")

    for node, new_text in zip(nodes, translated):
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
    record_id: Optional[str] = None,
) -> Tuple[Path, str]:
    """
    Full layout-preserving translation pipeline.

    Returns:
        (result_path, preview_text)
    """
    from app.core.progress import progress_log

    def log(msg: str) -> None:
        logger.info(msg)
        if record_id:
            progress_log(record_id, msg)

    output_dir.mkdir(parents=True, exist_ok=True)
    fmt = (source_format or "").lower()
    provisional = output_dir / f"{base_name}_translated"

    # PDF: text-first path (avoid thousands of HTML node API calls that hang)
    if fmt == "pdf":
        log("PDF 检测：采用正文抽取翻译路径（避免节点级卡顿）")
        try:
            from app.modules.convert.converter import _pdf_to_text_layout, _layout_text_to_markdown

            text = _pdf_to_text_layout(src)
            if not text.strip():
                raise RuntimeError("PDF 未提取到可翻译正文")
            log(f"正文抽取完成，约 {len(text)} 字符，开始分段翻译…")
            md = _layout_text_to_markdown(text)
            translated = translate_markdown(md, source_lang, target_lang)
            log("分段翻译完成，正在生成目标格式…")
            # write md then convert
            md_path = output_dir / f"{base_name}_translated.md"
            md_path.write_text(translated, encoding="utf-8")
            if target_format.lower() in ("markdown", "md"):
                return md_path, translated[:8000]
            if target_format.lower() == "txt":
                out = provisional.with_suffix(".txt")
                out.write_text(translated, encoding="utf-8")
                return out, translated[:8000]
            # wrap as simple HTML for html_to_target / pandoc
            simple_html = (
                "<!DOCTYPE html><html><head><meta charset=\"utf-8\"></head><body>\n"
                + "".join(f"<p>{_esc(p)}</p>\n" for p in translated.split("\n\n"))
                + "</body></html>"
            )
            result = html_to_target(simple_html, target_format, provisional)
            log(f"输出完成：{result.name}")
            return result, translated[:8000]
        except Exception as e:
            log(f"PDF 快速路径失败，回退 HTML 翻译：{e}")

    log(f"解析源文件为结构化 HTML（format={fmt}）…")
    html = file_to_html(src, source_format)
    log(f"HTML 解析完成，长度 {len(html)}，开始翻译文本节点…")
    translated_html = translate_html(html, source_lang, target_lang, record_id=record_id)
    log("文本节点翻译完成，正在生成目标文件…")

    preview = BeautifulSoup(translated_html, "html.parser").get_text("\n")
    preview = re.sub(r"\n{3,}", "\n\n", preview).strip()[:8000]

    result = html_to_target(translated_html, target_format, provisional)
    log(f"输出完成：{result.name}")
    return result, preview
