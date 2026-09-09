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


def translate_markdown(
    md: str,
    source_lang: str,
    target_lang: str,
    record_id: Optional[str] = None,
) -> str:
    """
    Protect fenced code / inline code, translate remaining text.
    Large docs: chunk by size with progress logs (avoids silent long waits).
    """
    from app.core.progress import progress_log
    from app.modules.translate.translator import get_active_provider, _iter_chunks

    fences: List[str] = []

    def _store_fence(m: re.Match) -> str:
        fences.append(m.group(0))
        return f"@@FENCE{len(fences)-1}@@"

    protected = re.sub(r"```[\s\S]*?```", _store_fence, md)
    protected = re.sub(r"`[^`\n]+`", _store_fence, protected)

    provider = get_active_provider()
    # Prefer bulk chunk translation for large bodies (faster + progress)
    if len(protected) > 8000:
        max_q = 4500 if provider == "google" else 450
        chunks = _iter_chunks(protected, max_q)
        total = max(len(chunks), 1)
        if record_id:
            progress_log(
                record_id,
                f"大文档分段翻译：共 {total} 段 · 引擎={provider} · 约 {len(protected)} 字符"
                + ("（免费引擎较慢，请耐心等待）" if provider == "mymemory" else ""),
            )

        def _prog(done: int, tot: int) -> None:
            if record_id:
                pct = int(done * 100 / tot) if tot else 0
                progress_log(record_id, f"翻译进度 {done}/{tot}（{pct}%）")

        out: List[str] = []
        for i, chunk in enumerate(chunks):
            if not chunk.strip():
                out.append(chunk)
            else:
                out.append(translate_text(chunk, source_lang, target_lang))
            if (i + 1) % 3 == 0 or i + 1 == total:
                _prog(i + 1, total)
        result = "".join(out)
    else:
        # Small doc: keep structure-aware block translation
        blocks = re.split(r"(\n\s*\n)", protected)
        work = [b for b in blocks if b and not re.fullmatch(r"\n\s*\n", b) and b.strip()]
        total = max(len(work), 1)
        done = 0
        if record_id:
            progress_log(record_id, f"分段翻译：约 {total} 个文本块 · 引擎={provider}")
        out_blocks: List[str] = []
        for block in blocks:
            if re.fullmatch(r"\n\s*\n", block or "") or not block.strip():
                out_blocks.append(block)
                continue
            m = re.match(r"^(#{1,6}\s+)(.*)$", block.strip(), re.DOTALL)
            if m:
                out_blocks.append(m.group(1) + translate_text(m.group(2), source_lang, target_lang))
            else:
                out_blocks.append(translate_text(block, source_lang, target_lang))
            done += 1
            if record_id and (done % 5 == 0 or done == total):
                progress_log(record_id, f"翻译进度 {done}/{total}（{int(done * 100 / total)}%）")
        result = "".join(out_blocks)

    for i, fence in enumerate(fences):
        result = result.replace(f"@@FENCE{i}@@", fence)
    return result


def _html_to_pdf_reportlab(html: str, output_path: Path) -> Path:
    """Build PDF from HTML tables/paragraphs using reportlab (no LaTeX)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Table,
        TableStyle,
        Paragraph,
        Spacer,
        PageBreak,
    )
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    output_path = output_path.with_suffix(".pdf")
    soup = BeautifulSoup(html, "html.parser")
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontSize=6,
        leading=7.5,
        wordWrap="CJK",
    )
    # Prefer fonts that support CJK if present on system
    font_name = "Helvetica"
    for fp in (
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "C:\\Windows\\Fonts\\msyh.ttc",
        "C:\\Windows\\Fonts\\simsun.ttc",
        "C:\\Windows\\Fonts\\arial.ttf",
    ):
        try:
            if Path(fp).is_file():
                pdfmetrics.registerFont(TTFont("SKBody", fp))
                font_name = "SKBody"
                cell_style.fontName = font_name
                break
        except Exception:
            continue

    story = []
    page_size = landscape(A4)

    def cell_para(text: str) -> Paragraph:
        t = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        t = t.replace("\n", "<br/>")
        return Paragraph(t, cell_style)

    tables = soup.find_all("table")
    if tables:
        for ti, table in enumerate(tables):
            data = []
            for tr in table.find_all("tr"):
                cells = tr.find_all(["td", "th"])
                data.append([cell_para(c.get_text("\n", strip=True)) for c in cells])
            if not data:
                continue
            ncols = max(len(r) for r in data)
            data = [r + [cell_para("")] * (ncols - len(r)) for r in data]
            usable = page_size[0] - 24 * mm
            # Prefer wider text columns for typical 9-col test reports
            if ncols >= 9:
                weights = [1.5, 0.6, 0.4, 2.2, 2.0, 2.0, 0.6, 0.9, 0.5] + [1.0] * (ncols - 9)
            elif ncols >= 5:
                weights = [1.2, 0.6] + [1.5] * (ncols - 3) + [0.6]
            else:
                weights = [1.0] * ncols
            wsum = sum(weights[:ncols]) or 1
            col_widths = [usable * (w / wsum) for w in weights[:ncols]]
            t = Table(data, colWidths=col_widths, repeatRows=1)
            t.setStyle(
                TableStyle(
                    [
                        ("FONTNAME", (0, 0), (-1, -1), font_name),
                        ("FONTSIZE", (0, 0), (-1, -1), 6),
                        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.9, 0.95, 1)),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 2),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            story.append(t)
            story.append(Spacer(1, 8 * mm))
    else:
        body = soup.get_text("\n")
        for para in body.split("\n"):
            if para.strip():
                story.append(cell_para(para.strip()))
                story.append(Spacer(1, 2 * mm))

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=page_size,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    doc.build(story or [Paragraph("(empty)", cell_style)])
    return output_path


def _html_to_docx_tables(html: str, output_path: Path) -> Path:
    """Prefer native python-docx tables when HTML contains <table>."""
    from docx import Document
    from docx.shared import Pt, Cm
    from docx.oxml.ns import qn

    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    output_path = output_path.with_suffix(".docx")
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(29.7)
    section.page_height = Cm(21.0)
    section.left_margin = Cm(1.2)
    section.right_margin = Cm(1.2)

    if not tables:
        for line in soup.get_text("\n").split("\n"):
            if line.strip():
                doc.add_paragraph(line.strip())
        doc.save(str(output_path))
        return output_path

    for table in tables:
        rows = table.find_all("tr")
        if not rows:
            continue
        ncols = max(len(r.find_all(["td", "th"])) for r in rows)
        if ncols < 1:
            continue
        dt = doc.add_table(rows=len(rows), cols=ncols)
        dt.style = "Table Grid"
        for ri, tr in enumerate(rows):
            cells = tr.find_all(["td", "th"])
            for ci in range(ncols):
                text = cells[ci].get_text("\n", strip=True) if ci < len(cells) else ""
                cell = dt.cell(ri, ci)
                cell.text = text
                for p in cell.paragraphs:
                    for run in p.runs:
                        run.font.size = Pt(8)
        doc.add_paragraph("")
    doc.save(str(output_path))
    return output_path


def html_to_target(html: str, target_format: str, output_path: Path) -> Path:
    target_format = target_format.lower()
    if target_format in ("html", "htm"):
        if output_path.suffix.lower() not in (".html", ".htm"):
            output_path = output_path.with_suffix(".html")
        if "<html" not in html.lower():
            html = (
                "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
                "<style>table{border-collapse:collapse;width:100%;font-size:12px}"
                "td,th{border:1px solid #999;padding:4px;vertical-align:top}"
                "th{background:#eef}</style></head><body>\n"
                + html
                + "\n</body></html>"
            )
        output_path.write_text(html, encoding="utf-8")
        return output_path

    if target_format == "docx" and "<table" in html.lower():
        try:
            return _html_to_docx_tables(html, output_path)
        except Exception as e:
            logger.warning("docx table path failed: %s", e)

    if target_format == "pdf":
        # 1) pandoc + latex if available
        with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8", delete=False) as t:
            t.write(html if "<html" in html.lower() else f"<html><body>{html}</body></html>")
            tpath = Path(t.name)
        try:
            out = output_path.with_suffix(".pdf")
            engine = None
            for e in ("lualatex", "xelatex", "pdflatex"):
                if _run(["which", e], timeout=5)[0] == 0:
                    engine = e
                    break
            if engine:
                cmd = [
                    "pandoc",
                    str(tpath),
                    "-f",
                    "html",
                    "-t",
                    "pdf",
                    "-o",
                    str(out),
                    f"--pdf-engine={engine}",
                ]
                code, _, err = _run(cmd, timeout=180)
                if code == 0 and out.exists():
                    return out
                logger.warning("pandoc pdf failed: %s", (err or "")[:200])
        finally:
            tpath.unlink(missing_ok=True)
        # 2) reportlab (always real PDF)
        try:
            return _html_to_pdf_reportlab(html, output_path)
        except Exception as e:
            logger.warning("reportlab pdf failed: %s", e)
            raise RuntimeError(
                "PDF 导出失败：请安装 LaTeX 或确保 reportlab 可用。"
                f" 详情: {e}"
            ) from e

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
                return _html_to_docx_tables(html, output_path)
            return out

        return html_to_target(html, "html", output_path)
    finally:
        tpath.unlink(missing_ok=True)


_STATUS_ZH = {
    "passed": "通过",
    "failed": "失败",
    "fail": "失败",
    "false": "否",
    "true": "是",
    "ok": "正常",
    "n/a": "不适用",
    "na": "不适用",
}


def _skip_cell_translate(text: str) -> bool:
    """Skip pure numbers / case IDs; status words handled by _map_status."""
    s = (text or "").strip()
    if not s:
        return True
    if re.fullmatch(r"DES-TC-\d+[\w\-]*", s, flags=re.I):
        return True
    if re.fullmatch(r"[\d\.\-\s:%]+", s):
        return True
    return False


def _map_status(text: str, target_lang: str) -> Optional[str]:
    """Return localized status if cell is a known token; else None."""
    s = (text or "").strip()
    if not s:
        return ""
    key = s.lower()
    if key in _STATUS_ZH:
        if (target_lang or "").lower().startswith("zh"):
            return _STATUS_ZH[key]
        return s
    return None


def _normalize_table(raw: list) -> list[list[str]]:
    """
    Repair pdfplumber merged-cell artifacts:
    - Status column often dumps all 'Passed' into row0 → split one value per row
    - Forward-fill only test-id (col 0), never multi-line status blobs
    """
    if not raw:
        return []
    width = max(len(r) for r in raw if r)
    rows: list[list[str]] = []
    for r in raw:
        cells = [("" if c is None else str(c).replace("\r", "").strip()) for c in (r or [])]
        cells += [""] * (width - len(cells))
        rows.append(cells)

    for col_idx in range(width):
        first = rows[0][col_idx] if rows else ""
        if not first or "\n" not in first:
            continue
        lines = [ln.strip() for ln in first.split("\n") if ln.strip()]
        if len(lines) < 2:
            continue
        empty_tail = sum(1 for r in rows[1:] if not (r[col_idx] or "").strip())
        if empty_tail >= max(1, len(rows) // 2):
            for i in range(len(rows)):
                if i < len(lines):
                    rows[i][col_idx] = lines[i]
                elif not rows[i][col_idx]:
                    tok = lines[-1]
                    rows[i][col_idx] = (
                        tok
                        if re.fullmatch(r"(Passed|Failed|FALSE|TRUE|OK)", tok, re.I)
                        else ""
                    )

    for r in rows:
        for i, c in enumerate(r):
            lines = [ln.strip() for ln in c.split("\n") if ln.strip()]
            if len(lines) > 1 and all(ln == lines[0] for ln in lines):
                r[i] = lines[0]
            if re.search(r"uppa/|Sssheudtdow", c, re.I):
                cleaned = [ln for ln in lines if not re.search(r"uppa/|Sssheudtdow", ln, re.I)]
                if cleaned and all(
                    re.fullmatch(r"(Passed|Failed|FALSE|TRUE|OK|通过|失败)", x, re.I)
                    for x in cleaned
                ):
                    r[i] = cleaned[0]
                else:
                    r[i] = cleaned[0] if len(cleaned) == 1 else "\n".join(cleaned[:3])

    if width >= 1:
        last_id = ""
        for r in rows:
            if r[0].strip():
                r[0] = r[0].split("\n")[0].strip()
                last_id = r[0]
            elif last_id:
                r[0] = last_id

    return rows


def _translate_pdf_as_tables(
    src: Path,
    source_lang: str,
    target_lang: str,
    record_id: Optional[str] = None,
    log=None,
) -> Tuple[Optional[str], str]:
    """
    Extract PDF tables, translate cells, rebuild HTML tables.
    - Merge same-width tables across pages into one continuous table
    - Cache unique cell text so repeated cells are translated once
    - Always translate description columns (not only status)
    """
    try:
        import pdfplumber
    except ImportError:
        return None, ""

    from app.core.progress import progress_log
    from app.modules.translate.translator import get_active_provider

    def _log(msg: str) -> None:
        logger.info(msg)
        if log:
            log(msg)
        elif record_id:
            progress_log(record_id, msg)

    all_tables: list[list[list[str]]] = []
    with pdfplumber.open(str(src)) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                norm = _normalize_table(t)
                if not norm or len(norm) < 2:
                    continue
                if max(len(r) for r in norm) < 3:
                    continue
                all_tables.append(norm)

    if not all_tables:
        return None, ""

    # Merge cross-page tables with the same column count (one logical table)
    widths = {len(t[0]) for t in all_tables if t}
    if len(all_tables) > 1 and len(widths) == 1:
        merged = [list(r) for r in all_tables[0]]
        for t in all_tables[1:]:
            # drop repeated header-like first row if step/id pattern continues
            start = 0
            if t and merged and len(t[0]) == len(merged[0]):
                # if first data col looks like continuation of step numbers, skip nothing
                start = 0
            merged.extend(list(r) for r in t[start:])
        all_tables = [merged]
        _log(f"跨页表格已合并为 1 张（共 {len(merged)} 行）")
    else:
        _log(f"检测到 {len(all_tables)} 张表格")

    # Collect unique texts that need API translation
    cache: dict[str, str] = {}
    to_translate: list[str] = []
    for table in all_tables:
        for row in table:
            for cell in row:
                if not cell or not cell.strip():
                    continue
                if _map_status(cell, target_lang) is not None:
                    continue
                if _skip_cell_translate(cell):
                    continue
                if cell not in cache:
                    cache[cell] = ""  # placeholder
                    to_translate.append(cell)

    provider = get_active_provider()
    # Prefer explicit English source for ASCII-heavy test reports
    src_lang = source_lang
    if (source_lang or "auto").lower() in ("auto", "autodetect", ""):
        sample = " ".join(to_translate[:5])
        ascii_ratio = (sum(1 for ch in sample if ord(ch) < 128) / max(len(sample), 1))
        if ascii_ratio > 0.85:
            src_lang = "en"
            _log("源语言自动判定为 en（英文测试记录）")

    _log(
        f"需翻译唯一单元格 {len(to_translate)} 个 · 引擎={provider} · "
        f"{src_lang}→{target_lang}"
    )

    for i, text in enumerate(to_translate):
        try:
            result = translate_text(text, src_lang, target_lang)
            # If provider returned identical long text, retry with forced en
            if (
                result.strip() == text.strip()
                and len(text) > 15
                and src_lang != "en"
            ):
                result = translate_text(text, "en", target_lang)
            # Only warn when targeting Chinese and no CJK produced for long sentences
            if (
                result.strip() == text.strip()
                and len(text) > 25
                and (target_lang or "").lower().startswith("zh")
                and not __import__("re").search(r"[\u4e00-\u9fff]", result)
            ):
                _log(f"警告：长句仍无中文，接口可能限流: {text[:40]}…")
            cache[text] = result
        except Exception as e:
            logger.warning("cell translate failed: %s", e)
            _log(f"单元格翻译失败，保留原文: {type(e).__name__}")
            cache[text] = text
        if (i + 1) % 5 == 0 or i + 1 == len(to_translate):
            _log(f"翻译进度 {i + 1}/{len(to_translate)}")

    def tr_cell(cell: str) -> str:
        if not cell or not str(cell).strip():
            return cell or ""
        status = _map_status(cell, target_lang)
        if status is not None:
            return status
        if _skip_cell_translate(cell):
            return cell
        return cache.get(cell, cell)

    html_parts: list[str] = [
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">",
        "<style>table{border-collapse:collapse;width:100%;font-size:12px;margin-bottom:16px}",
        "td,th{border:1px solid #666;padding:4px 6px;vertical-align:top;white-space:pre-wrap}",
        "th{background:#e8f0fe;font-weight:600}</style></head><body>",
    ]
    preview_lines: list[str] = []

    for ti, table in enumerate(all_tables):
        if len(all_tables) > 1:
            html_parts.append(f"<h3>表 {ti + 1}</h3>")
        html_parts.append("<table>")
        for ri, row in enumerate(table):
            html_parts.append("<tr>")
            for cell in row:
                translated = tr_cell(cell)
                html_parts.append(f"<td>{_esc(translated)}</td>")
                if ri < 2:
                    preview_lines.append(translated[:100])
            html_parts.append("</tr>")
        html_parts.append("</table>")

    _log("表格翻译完成，组装输出…")
    html_parts.append("</body></html>")
    return "\n".join(html_parts), "\n".join(preview_lines)[:8000]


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

    # PDF: prefer table structure when detected (test reports, forms, etc.)
    if fmt == "pdf":
        try:
            html_tables, preview = _translate_pdf_as_tables(
                src, source_lang, target_lang, record_id=record_id, log=log
            )
            if html_tables:
                log("表格翻译完成，正在生成目标格式…")
                result = html_to_target(html_tables, target_format, provisional)
                if target_format.lower() == "pdf" and result.suffix.lower() != ".pdf":
                    raise RuntimeError(f"PDF 导出结果异常: {result.name}")
                log(f"输出完成：{result.name}")
                return result, preview
        except Exception as e:
            log(f"表格路径失败，回退正文翻译：{e}")

        log("PDF 检测：采用正文抽取翻译路径")
        try:
            from app.modules.convert.converter import _pdf_to_text_layout, _layout_text_to_markdown

            text = _pdf_to_text_layout(src)
            if not text.strip():
                raise RuntimeError("PDF 未提取到可翻译正文")
            log(f"正文抽取完成，约 {len(text)} 字符，开始分段翻译…")
            if len(text) > 100_000:
                log(
                    f"文档较大（{len(text)} 字符），翻译可能需要数分钟；"
                    "建议配置 GOOGLE_TRANSLATE_API_KEY 以加速"
                )
            md = _layout_text_to_markdown(text)
            translated = translate_markdown(md, source_lang, target_lang, record_id=record_id)
            log("分段翻译完成，正在生成目标格式…")
            md_path = output_dir / f"{base_name}_translated.md"
            md_path.write_text(translated, encoding="utf-8")
            if target_format.lower() in ("markdown", "md"):
                return md_path, translated[:8000]
            if target_format.lower() == "txt":
                out = provisional.with_suffix(".txt")
                out.write_text(translated, encoding="utf-8")
                return out, translated[:8000]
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
