"""
Real file conversion engine for SK Platform.

Pipeline:
  1. Source file → intermediate (prefer structure-preserving HTML for PDF)
  2. Intermediate → target format

PDF layout preservation strategy (best-effort):
  - Source PDF → complex HTML via pdftohtml (-c -s -noframes), keeps positions/fonts better
  - Enrich with pdfplumber tables when available
  - HTML → Markdown/DOCX/etc. via pandoc (structure retained better than plain text)
  - Fallback chain: pdftohtml → pdftotext -layout → pandoc
  - Target PDF: pandoc + lualatex/pdflatex for higher quality output
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

PANDOC_TO = {
    "markdown": ("markdown", ".md"),
    "md": ("markdown", ".md"),
    "html": ("html", ".html"),
    "txt": ("plain", ".txt"),
    "docx": ("docx", ".docx"),
    "pdf": ("pdf", ".pdf"),
}


def _run(cmd: list[str], timeout: int = 180) -> Tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            shell=False,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired:
        return -1, "", "command timeout"
    except FileNotFoundError as e:
        return -1, "", str(e)


def _which(name: str) -> Optional[str]:
    return shutil.which(name)


def _resolve_pandoc() -> Optional[str]:
    """
    Locate pandoc binary.
    Order: PANDOC_PATH config → PATH → common Windows install locations.
    """
    try:
        from app.core.config import get_settings

        configured = (get_settings().PANDOC_PATH or "").strip().strip('"')
        if configured:
            p = Path(configured)
            if p.is_file():
                return str(p)
    except Exception:
        pass

    found = _which("pandoc")
    if found:
        return found

    # Common Windows install paths
    candidates = [
        Path(r"C:\Program Files\Pandoc\pandoc.exe"),
        Path(r"C:\Program Files (x86)\Pandoc\pandoc.exe"),
    ]
    home = Path.home()
    candidates.append(home / "AppData" / "Local" / "Pandoc" / "pandoc.exe")

    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _pandoc_missing_message() -> str:
    return (
        "未找到 pandoc，无法完成 DOCX/HTML/PDF 等格式转换。"
        "请安装 Pandoc（https://pandoc.org/installing.html），"
        "并将其加入系统 PATH，或在 .env 中设置 PANDOC_PATH="
        r"C:\Program Files\Pandoc\pandoc.exe"
        " 后重启后端。"
    )


def _markdown_to_docx_fallback(markdown_content: str, output_path: Path) -> Path:
    """
    Fallback when pandoc is unavailable: build a simple DOCX via python-docx.
    Layout is plain paragraphs (not full Markdown fidelity).
    """
    try:
        from docx import Document
    except ImportError as e:
        raise RuntimeError(
            _pandoc_missing_message()
            + " 另：未安装 python-docx，无法使用备用 DOCX 导出。可执行: pip install python-docx"
        ) from e

    if output_path.suffix.lower() != ".docx":
        output_path = output_path.with_suffix(".docx")

    doc = Document()
    # Strip simple markdown markers for readability
    text = markdown_content.replace("\r\n", "\n")
    for block in re.split(r"\n\s*\n", text):
        line = block.strip()
        if not line:
            continue
        # Headings
        m = re.match(r"^(#{1,6})\s+(.*)$", line, re.DOTALL)
        if m:
            level = min(len(m.group(1)), 4)
            plain = re.sub(r"[*_`]+", "", m.group(2)).strip()
            doc.add_heading(plain, level=level)
            continue
        plain = re.sub(r"[*_`]+", "", line)
        for ln in plain.split("\n"):
            ln = ln.strip()
            if not ln:
                continue
            # list item
            lm = re.match(r"^[-*+]\s+(.*)$", ln) or re.match(r"^\d+\.\s+(.*)$", ln)
            if lm:
                doc.add_paragraph(lm.group(1), style="List Bullet")
            else:
                doc.add_paragraph(ln)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


# ---------------------------------------------------------------------------
# Page count
# ---------------------------------------------------------------------------

def get_pdf_page_count(file_path: Path) -> int:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        return max(1, len(reader.pages))
    except Exception as e:
        logger.warning("pypdf page count failed: %s", e)

    code, out, _ = _run(["pdfinfo", str(file_path)], timeout=30)
    if code == 0:
        for line in out.splitlines():
            if line.lower().startswith("pages:"):
                try:
                    return max(1, int(line.split(":")[1].strip()))
                except ValueError:
                    pass
    return 1


def estimate_pages(file_path: Path, source_format: str, file_size: int) -> int:
    if source_format == "pdf" and file_path.exists():
        return get_pdf_page_count(file_path)
    if source_format in ("docx", "doc"):
        return max(1, file_size // 35000)
    if source_format in ("markdown", "txt", "html"):
        return max(1, file_size // 2500)
    return max(1, file_size // 40000)


# ---------------------------------------------------------------------------
# Scanned PDF detection & OCR
# ---------------------------------------------------------------------------

SCAN_WARNING = (
    "检测到该文件为扫描件（或文本层极少）。已启用 OCR 识别。"
    "若原件不够清晰、存在倾斜、污渍或手写内容，转换结果可能无法完全准确，请人工校对。"
)

# chars per page below this → treat as scanned
_SCAN_CHARS_PER_PAGE = 40


def extract_embedded_text(file_path: Path, max_pages: int = 5) -> str:
    """Extract existing text layer from first N pages."""
    if _which("pdftotext"):
        code, out, _ = _run(
            ["pdftotext", "-f", "1", "-l", str(max_pages), "-enc", "UTF-8", str(file_path), "-"],
            timeout=60,
        )
        if code == 0 and (out or "").strip():
            return out or ""

    # Python fallback (Windows without Poppler)
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        parts = []
        for i, page in enumerate(reader.pages[: max(1, max_pages)]):
            try:
                parts.append(page.extract_text() or "")
            except Exception:
                pass
        return "\n".join(parts)
    except Exception as e:
        logger.warning("extract_embedded_text fallback failed: %s", e)
        return ""


def is_scanned_pdf(file_path: Path) -> bool:
    """
    Heuristic: if average extractable characters per page is very low,
    treat as scanned / image-only PDF.
    """
    pages = get_pdf_page_count(file_path)
    sample_pages = min(pages, 5)
    text = extract_embedded_text(file_path, max_pages=sample_pages)
    # Count non-whitespace
    meaningful = len(re.sub(r"\s+", "", text))
    avg = meaningful / max(sample_pages, 1)
    logger.info("scan-detect pages=%s sample_chars=%s avg=%.1f", pages, meaningful, avg)
    return avg < _SCAN_CHARS_PER_PAGE


def _tesseract_lang() -> str:
    """Prefer chi_sim+eng when both available."""
    code, out, _ = _run(["tesseract", "--list-langs"], timeout=10)
    langs = set()
    if code == 0:
        for line in out.splitlines():
            line = line.strip()
            if line and not line.startswith("List"):
                langs.add(line)
    if "chi_sim" in langs and "eng" in langs:
        return "chi_sim+eng"
    if "chi_sim" in langs:
        return "chi_sim"
    if "eng" in langs:
        return "eng"
    return "eng"


def ocr_pdf_to_text(src: Path, max_pages: Optional[int] = None) -> Tuple[str, str]:
    """
    Render PDF pages to images and OCR with tesseract.
    Returns (markdown_text, quality_note).
    """
    if not _which("pdftoppm") or not _which("tesseract"):
        raise RuntimeError("OCR 依赖缺失：需要 pdftoppm 与 tesseract")

    lang = _tesseract_lang()
    pages = get_pdf_page_count(src)
    limit = pages if max_pages is None else min(pages, max_pages)

    chunks: list[str] = []
    low_confidence_pages = 0

    with tempfile.TemporaryDirectory(prefix="sk_ocr_") as tmp:
        work = Path(tmp)
        # Render at 200 DPI — balance quality vs speed
        prefix = work / "page"
        cmd = ["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", str(limit), str(src), str(prefix)]
        code, _, err = _run(cmd, timeout=max(120, limit * 20))
        if code != 0:
            raise RuntimeError(f"pdftoppm 渲染失败: {err[:300]}")

        images = sorted(work.glob("page-*.png")) or sorted(work.glob("page*.png"))
        if not images:
            raise RuntimeError("未能渲染 PDF 页面图像，无法 OCR")

        for idx, img in enumerate(images, start=1):
            # tsv for rough confidence; also get plain text
            out_base = work / f"ocr_{idx}"
            code, _, err = _run(
                ["tesseract", str(img), str(out_base), "-l", lang, "--psm", "3", "tsv"],
                timeout=90,
            )
            text_code, _, _ = _run(
                ["tesseract", str(img), str(out_base) + "_txt", "-l", lang, "--psm", "3"],
                timeout=90,
            )
            txt_file = Path(str(out_base) + "_txt.txt")
            page_text = ""
            if txt_file.exists():
                page_text = txt_file.read_text(encoding="utf-8", errors="ignore").strip()

            # Rough confidence from tsv
            tsv_file = Path(str(out_base) + ".tsv")
            confs = []
            if tsv_file.exists():
                try:
                    lines = tsv_file.read_text(encoding="utf-8", errors="ignore").splitlines()[1:]
                    for line in lines:
                        parts = line.split("\t")
                        if len(parts) >= 11:
                            try:
                                c = float(parts[10])
                                if c >= 0:
                                    confs.append(c)
                            except ValueError:
                                pass
                except Exception:
                    pass
            avg_conf = sum(confs) / len(confs) if confs else 0
            if avg_conf and avg_conf < 60:
                low_confidence_pages += 1

            chunks.append(f"## Page {idx}\n\n{page_text}\n" if page_text else f"## Page {idx}\n\n*(本页未识别到文字)*\n")

    full = "\n".join(chunks).strip()
    note = SCAN_WARNING
    if low_confidence_pages:
        note += f" 其中约 {low_confidence_pages} 页 OCR 置信度较低，请重点核对。"
    return full, note


def detect_scan_and_warning(file_path: Path, source_format: str) -> Tuple[bool, Optional[str]]:
    """Called on upload for early user warning."""
    if source_format != "pdf":
        return False, None
    try:
        if is_scanned_pdf(file_path):
            return True, SCAN_WARNING
    except Exception as e:
        logger.warning("scan detect failed: %s", e)
    return False, None


# ---------------------------------------------------------------------------
# PDF → structured intermediate (layout-preserving)
# ---------------------------------------------------------------------------

def _pdf_to_html_pdftohtml(src: Path, work_dir: Path) -> Optional[Path]:
    """
    Use poppler pdftohtml complex mode for better layout retention.
    -c  complex document
    -s  single document
    -noframes
    -dataurls  embed images as data URLs when possible
    """
    if not _which("pdftohtml"):
        return None

    out_html = work_dir / "pdftohtml_out.html"
    cmd = [
        "pdftohtml",
        "-c",
        "-s",
        "-noframes",
        "-enc",
        "UTF-8",
        "-q",
        str(src),
        str(out_html),
    ]
    # -dataurls may not exist on very old poppler; try with it first
    code, _, err = _run(cmd + ["-dataurls"], timeout=180)
    if code != 0 or not out_html.exists():
        code, _, err = _run(cmd, timeout=180)

    if code == 0 and out_html.exists() and out_html.stat().st_size > 50:
        return out_html

    # pdftohtml sometimes writes <name>s.html
    candidates = list(work_dir.glob("*.html"))
    for c in candidates:
        if c.stat().st_size > 50:
            return c
    logger.warning("pdftohtml failed: %s", err[:300] if err else "no output")
    return None


def _is_meaningful_table(table: list) -> bool:
    """Filter pdfplumber false positives (paragraphs split into 1-col 'tables')."""
    if not table or len(table) < 2:
        return False
    cols = max(len(r) for r in table if r)
    if cols < 2:
        return False
    # Need at least 2 rows with 2+ non-empty cells
    rich_rows = 0
    for row in table:
        nonempty = sum(1 for c in row if c and str(c).strip())
        if nonempty >= 2:
            rich_rows += 1
    return rich_rows >= 2


def _pdf_tables_markdown(src: Path) -> str:
    """Extract real tables via pdfplumber; skip text-as-table noise."""
    try:
        import pdfplumber
    except ImportError:
        return ""

    chunks: list[str] = []
    try:
        with pdfplumber.open(str(src)) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables, start=1):
                    if not table or not any(table):
                        continue
                    if not _is_meaningful_table(table):
                        continue
                    md = _table_to_markdown(table)
                    if md:
                        chunks.append(f"\n\n<!-- table page={i} index={t_idx} -->\n\n{md}\n")
    except Exception as e:
        logger.warning("pdfplumber table extract failed: %s", e)
    return "".join(chunks)


def _table_to_markdown(table: list) -> str:
    """Convert a pdfplumber table (list of rows) to GitHub-flavored Markdown."""
    if not table:
        return ""
    # Normalize cells
    rows = []
    for row in table:
        cells = [("" if c is None else str(c).replace("\n", " ").strip()) for c in row]
        rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]

    header = rows[0]
    body = rows[1:] if len(rows) > 1 else []
    # If first row looks empty, synthesize header
    if all(not c for c in header) and body:
        header = [f"Col{i+1}" for i in range(width)]
        body = rows

    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for r in body:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def _pdf_to_text_pypdf(src: Path) -> str:
    """Pure-Python text extract (works on Windows without Poppler)."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(src))
        parts: list[str] = []
        for i, page in enumerate(reader.pages, start=1):
            try:
                t = page.extract_text() or ""
            except Exception as e:
                logger.warning("pypdf page %s extract failed: %s", i, e)
                t = ""
            if t.strip():
                parts.append(t.strip())
        return "\n\n".join(parts)
    except Exception as e:
        logger.warning("pypdf text extract failed: %s", e)
        return ""


def _pdf_to_text_pdfplumber(src: Path) -> str:
    try:
        import pdfplumber
    except ImportError:
        return ""
    parts: list[str] = []
    try:
        with pdfplumber.open(str(src)) as pdf:
            for page in pdf.pages:
                t = page.extract_text(layout=True) or page.extract_text() or ""
                if t.strip():
                    parts.append(t.strip())
        return "\n\n".join(parts)
    except Exception as e:
        logger.warning("pdfplumber text extract failed: %s", e)
        return ""


def _pdf_to_text_layout(src: Path) -> str:
    """
    Extract text from PDF.
    Order: pdftotext (Poppler) → pdfplumber → pypdf.
    Last two work on Windows without installing Poppler.
    """
    if _which("pdftotext"):
        code, out, err = _run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(src), "-"],
            timeout=120,
        )
        if code == 0 and out.strip():
            logger.info("text extract via pdftotext chars=%s", len(out))
            return out
        logger.warning("pdftotext -layout failed: %s", (err or "")[:300])
    else:
        logger.info("pdftotext not in PATH; using Python extractors")

    text = _pdf_to_text_pdfplumber(src)
    if text.strip():
        logger.info("text extract via pdfplumber chars=%s", len(text))
        return text

    text = _pdf_to_text_pypdf(src)
    if text.strip():
        logger.info("text extract via pypdf chars=%s", len(text))
        return text

    logger.warning("all PDF text extractors returned empty for %s", src.name)
    return ""


def _html_to_markdown(html: str) -> str:
    pandoc_bin = _resolve_pandoc()
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(html)
        tmp_path = Path(tmp.name)
    try:
        if not pandoc_bin:
            logger.warning("pandoc missing in html→markdown; strip tags fallback")
            text = re.sub(r"<script[\s\S]*?</script>", "", html, flags=re.I)
            text = re.sub(r"<style[\s\S]*?</style>", "", text, flags=re.I)
            text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
            text = re.sub(r"</p>", "\n\n", text, flags=re.I)
            text = re.sub(r"<[^>]+>", "", text)
            return text
        code, out, err = _run(
            [
                pandoc_bin,
                str(tmp_path),
                "-f",
                "html",
                "-t",
                "markdown",
                "--wrap=none",
                "--extract-media=.",
            ],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out
        logger.warning("html→markdown failed: %s", err[:300] if err else "")
        # crude strip tags fallback
        text = re.sub(r"<script[\s\S]*?</script>", "", html, flags=re.I)
        text = re.sub(r"<style[\s\S]*?</style>", "", text, flags=re.I)
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
        text = re.sub(r"</p>", "\n\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        return text
    finally:
        tmp_path.unlink(missing_ok=True)


def _markdown_looks_like_pdftohtml_garbage(md: str) -> bool:
    """
    pdftohtml complex mode often yields markdown full of background images
    and absolute positioning wrappers — nearly unusable for DOCX/MD targets.
    """
    if not md or len(md.strip()) < 20:
        return True
    img_refs = len(re.findall(r"!\[.*?\]\(.*?\)", md))
    page_divs = md.count("page1-div") + md.count("position:relative")
    # High image density or positioning noise relative to text length
    plain = re.sub(r"\s+", "", re.sub(r"!\[.*?\]\(.*?\)", "", md))
    if img_refs >= 2 and len(plain) < 800:
        return True
    if page_divs >= 1 and img_refs >= 1:
        return True
    return False


def _layout_text_to_markdown(text: str) -> str:
    """Light cleanup of pdftotext -layout into readable markdown."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    blank = 0
    for line in lines:
        stripped = line.rstrip()
        if not stripped.strip():
            blank += 1
            if blank <= 2:
                out.append("")
            continue
        blank = 0
        out.append(stripped)
    body = "\n".join(out).strip()
    # Collapse 3+ blank lines
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body


def pdf_to_intermediate(
    src: Path,
    target_format: str,
    force_ocr: bool = False,
) -> Tuple[str, str, bool, Optional[str]]:
    """
    Convert PDF to intermediate content.

    Strategy:
      - Scanned / image-only → OCR
      - Target HTML → prefer pdftohtml (visual layout)
      - Target MD/DOCX/TXT → prefer pdftotext -layout (clean readable text);
        avoid pdftohtml garbage (background screenshots as images)

    Returns:
        (content, intermediate_kind, is_scanned, quality_warning)
    """
    target_format = (target_format or "markdown").lower()
    logger.info("pdf_to_intermediate src=%s target=%s force_ocr=%s", src, target_format, force_ocr)

    scanned = force_ocr or is_scanned_pdf(src)
    warning: Optional[str] = SCAN_WARNING if scanned else None
    logger.info("scan_detect scanned=%s pages~=%s", scanned, get_pdf_page_count(src))

    if scanned:
        try:
            ocr_text, ocr_note = ocr_pdf_to_text(src)
            warning = ocr_note
            if ocr_text.strip():
                logger.info("OCR success chars=%s", len(ocr_text))
                return ocr_text, "markdown", True, warning
        except Exception as e:
            logger.warning("OCR failed, fallback to normal extract: %s", e)
            warning = SCAN_WARNING + f" OCR 过程出现问题（{e}），已尝试常规提取。"

    tables_md = _pdf_tables_markdown(src)

    # --- Prefer clean text for document-like outputs (docx/md/txt) ---
    if target_format in ("markdown", "md", "docx", "txt", "pdf"):
        text = _pdf_to_text_layout(src)
        if text.strip():
            md = _layout_text_to_markdown(text)
            if tables_md:
                md = md.rstrip() + "\n\n## Extracted Tables\n" + tables_md
            logger.info("using pdftotext-layout chars=%s", len(md))
            return md, "markdown", scanned, warning

    # --- HTML target or text extraction empty: try pdftohtml ---
    with tempfile.TemporaryDirectory(prefix="sk_pdf_") as tmp:
        work = Path(tmp)
        html_path = _pdf_to_html_pdftohtml(src, work)

        if html_path and html_path.exists():
            html_content = html_path.read_text(encoding="utf-8", errors="ignore")
            logger.info("pdftohtml bytes=%s", len(html_content))

            if target_format == "html":
                if tables_md:
                    html_content += (
                        "\n<section id=\"extracted-tables\">\n"
                        "<h2>Extracted Tables</h2>\n"
                        f"<pre>{_escape_html(tables_md)}</pre>\n"
                        "</section>\n"
                    )
                return html_content, "html", scanned, warning

            md = _html_to_markdown(html_content)
            if tables_md:
                md = md.rstrip() + "\n\n## Extracted Tables\n" + tables_md

            if md.strip() and not _markdown_looks_like_pdftohtml_garbage(md):
                logger.info("using pdftohtml→markdown chars=%s", len(md))
                return md, "markdown", scanned, warning

            logger.warning("pdftohtml markdown looks unusable; prefer text/OCR")

        text = _pdf_to_text_layout(src)
        if text.strip():
            md = _layout_text_to_markdown(text)
            if tables_md:
                md = md.rstrip() + "\n\n## Extracted Tables\n" + tables_md
            logger.info("fallback text extract chars=%s", len(md))
            return md, "markdown", scanned, warning

        # Pandoc cannot read PDF as input — do not call it for PDF→text.
        if not scanned:
            try:
                ocr_text, ocr_note = ocr_pdf_to_text(src)
                logger.info("last-resort OCR chars=%s", len(ocr_text or ""))
                return ocr_text, "markdown", True, ocr_note
            except Exception as e:
                logger.warning("last-resort OCR failed: %s", e)
                ocr_err = str(e)
        else:
            ocr_err = "already tried OCR"

        raise RuntimeError(
            "PDF 文本提取失败：未得到可用正文。"
            "请确认已 pip install pypdf pdfplumber；"
            "若为扫描件请安装 Tesseract 与 Poppler(pdftoppm)。"
            f" 详情: {ocr_err[:300]}"
        )


def _escape_html(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ---------------------------------------------------------------------------
# Generic source → markdown / intermediate
# ---------------------------------------------------------------------------

def source_to_markdown(src: Path, source_format: str) -> str:
    """Non-PDF sources → Markdown string."""
    source_format = source_format.lower()

    if source_format in ("markdown", "md", "txt"):
        return src.read_text(encoding="utf-8", errors="ignore")

    if source_format in ("html", "htm"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "html", "-t", "markdown", "--wrap=none"],
            timeout=90,
        )
        if code == 0 and out.strip():
            return out
        return src.read_text(encoding="utf-8", errors="ignore")

    if source_format in ("docx", "doc"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "docx", "-t", "markdown", "--wrap=none"],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out
        raise RuntimeError(f"pandoc docx→markdown failed: {err[:500]}")

    if source_format == "pdf":
        content, kind, _, _ = pdf_to_intermediate(src, target_format="markdown")
        if kind == "html":
            return _html_to_markdown(content)
        return content

    raise RuntimeError(f"Unsupported source format: {source_format}")


# ---------------------------------------------------------------------------
# Markdown / intermediate → target
# ---------------------------------------------------------------------------

def _select_pdf_engine() -> Optional[str]:
    for engine in ("lualatex", "xelatex", "pdflatex"):
        if _which(engine):
            return engine
    return None


def markdown_to_target(
    markdown_content: str,
    target_format: str,
    output_path: Path,
) -> Path:
    target_format = target_format.lower()
    if target_format not in PANDOC_TO:
        raise RuntimeError(f"Unsupported target format: {target_format}")

    pandoc_to, ext = PANDOC_TO[target_format]
    if output_path.suffix.lower() != ext:
        output_path = output_path.with_suffix(ext)

    if target_format in ("markdown", "md"):
        output_path.write_text(markdown_content, encoding="utf-8")
        return output_path

    if target_format == "txt":
        output_path.write_text(markdown_content, encoding="utf-8")
        return output_path

    pandoc_bin = _resolve_pandoc()

    # DOCX fallback without pandoc
    if not pandoc_bin and target_format == "docx":
        logger.warning("pandoc not found; using python-docx fallback for DOCX")
        return _markdown_to_docx_fallback(markdown_content, output_path)

    if not pandoc_bin:
        raise RuntimeError(_pandoc_missing_message())

    # Ensure parent dir exists (Windows)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(markdown_content)
        tmp_path = Path(tmp.name)

    try:
        cmd = [
            pandoc_bin,
            str(tmp_path),
            "-f",
            "markdown",
            "-t",
            pandoc_to,
            "-o",
            str(output_path),
        ]

        if target_format == "html":
            cmd += ["--standalone", "--metadata", "charset=utf-8"]

        if target_format == "pdf":
            engine = _select_pdf_engine()
            if engine:
                cmd += [f"--pdf-engine={engine}"]
            else:
                logger.warning("No LaTeX PDF engine found; falling back to HTML")
                output_path = output_path.with_suffix(".html")
                cmd = [
                    pandoc_bin,
                    str(tmp_path),
                    "-f",
                    "markdown",
                    "-t",
                    "html",
                    "-o",
                    str(output_path),
                    "--standalone",
                ]

        if target_format == "docx":
            cmd += ["--resource-path=."]

        code, out, err = _run(cmd, timeout=180)
        if code != 0:
            err_text = (err or out or "").strip()
            # Common Windows: pandoc missing → FileNotFoundError text
            if "WinError 2" in err_text or "找不到" in err_text or "not found" in err_text.lower():
                if target_format == "docx":
                    logger.warning("pandoc invoke failed (%s); docx fallback", err_text[:200])
                    return _markdown_to_docx_fallback(markdown_content, output_path)
                raise RuntimeError(_pandoc_missing_message() + f" 原始错误: {err_text[:300]}")
            # pandoc exists but conversion failed → try docx fallback
            if target_format == "docx":
                logger.warning("pandoc markdown→docx failed (%s); fallback", err_text[:200])
                return _markdown_to_docx_fallback(markdown_content, output_path)
            raise RuntimeError(f"pandoc markdown→{target_format} failed: {err_text[:500]}")
        if not output_path.exists():
            if target_format == "docx":
                return _markdown_to_docx_fallback(markdown_content, output_path)
            raise RuntimeError(f"pandoc did not produce output: {output_path}")
        return output_path
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def html_to_target(html_content: str, target_format: str, output_path: Path) -> Path:
    """When intermediate is already HTML (PDF layout path), convert to target."""
    target_format = target_format.lower()

    if target_format == "html":
        if output_path.suffix.lower() != ".html":
            output_path = output_path.with_suffix(".html")
        # Ensure basic HTML document wrapper if missing
        content = html_content
        if "<html" not in content.lower():
            content = (
                "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
                "<title>converted</title></head><body>\n"
                + content
                + "\n</body></html>"
            )
        output_path.write_text(content, encoding="utf-8")
        return output_path

    # HTML → other formats via pandoc
    md = _html_to_markdown(html_content)
    return markdown_to_target(md, target_format, output_path)


# ---------------------------------------------------------------------------
# PDF → DOCX with embedded images (screenshots)
# ---------------------------------------------------------------------------

def _extract_pdf_images(src: Path, work_dir: Path) -> list[list[Path]]:
    """
    Extract embedded images per page. Returns list[page_index] -> list of image paths.
    Uses pypdf + Pillow (no Poppler required).
    """
    from pypdf import PdfReader

    try:
        from PIL import Image
    except ImportError:
        logger.warning("Pillow not installed; cannot embed PDF images into DOCX")
        return []

    reader = PdfReader(str(src))
    per_page: list[list[Path]] = []
    work_dir.mkdir(parents=True, exist_ok=True)
    min_side = 40  # skip tiny icons

    for pi, page in enumerate(reader.pages):
        paths: list[Path] = []
        try:
            resources = page.get("/Resources")
            if not resources:
                per_page.append(paths)
                continue
            xobj = resources.get("/XObject")
            if xobj is None:
                per_page.append(paths)
                continue
            xobj = xobj.get_object()
            for name in xobj:
                obj = xobj[name]
                if obj.get("/Subtype") != "/Image":
                    continue
                try:
                    width = int(obj["/Width"])
                    height = int(obj["/Height"])
                    if width < min_side or height < min_side:
                        continue
                    data = obj.get_data()
                    filt = obj.get("/Filter")
                    filt_s = str(filt) if filt else ""
                    out = work_dir / f"p{pi+1}_{name[1:] if str(name).startswith('/') else name}.png"

                    if "DCT" in filt_s or "JPX" in filt_s:
                        # JPEG / JP2 bitstream
                        ext = ".jpg" if "DCT" in filt_s else ".jp2"
                        raw = work_dir / (out.stem + ext)
                        raw.write_bytes(data)
                        try:
                            im = Image.open(raw)
                            im.save(out)
                            paths.append(out)
                        except Exception:
                            paths.append(raw)
                        continue

                    # Raw samples (FlateDecode etc.)
                    cs = obj.get("/ColorSpace")
                    mode = "RGB"
                    if cs == "/DeviceGray" or (isinstance(cs, str) and "Gray" in cs):
                        mode = "L"
                    elif cs == "/DeviceCMYK" or (isinstance(cs, str) and "CMYK" in cs):
                        mode = "CMYK"
                    expected = width * height * (1 if mode == "L" else 3 if mode == "RGB" else 4)
                    if len(data) < width * height:
                        continue
                    # trim/pad
                    need = width * height * (1 if mode == "L" else 3 if mode == "RGB" else 4)
                    if len(data) < need:
                        continue
                    im = Image.frombytes(mode, (width, height), data[:need])
                    if mode == "CMYK":
                        im = im.convert("RGB")
                    im.save(out, format="PNG")
                    paths.append(out)
                except Exception as e:
                    logger.debug("skip image %s page %s: %s", name, pi + 1, e)
        except Exception as e:
            logger.warning("image extract page %s failed: %s", pi + 1, e)
        per_page.append(paths)

    total = sum(len(x) for x in per_page)
    logger.info("extracted %s images from %s pages", total, len(per_page))
    return per_page


def _page_texts_pdfplumber(src: Path) -> list[str]:
    try:
        import pdfplumber
    except ImportError:
        return []
    texts: list[str] = []
    try:
        with pdfplumber.open(str(src)) as pdf:
            for page in pdf.pages:
                t = page.extract_text(layout=True) or page.extract_text() or ""
                texts.append(t)
    except Exception as e:
        logger.warning("pdfplumber per-page text failed: %s", e)
    return texts


def _font_is_bold(fontname: str) -> bool:
    n = (fontname or "").lower()
    return "bold" in n or "black" in n or "heavy" in n


def _font_is_italic(fontname: str) -> bool:
    n = (fontname or "").lower()
    return "italic" in n or "oblique" in n


def _map_font_name(fontname: str) -> str:
    n = (fontname or "").lower()
    if "courier" in n or "mono" in n or "consolas" in n:
        return "Consolas"
    if "times" in n:
        return "Times New Roman"
    if "arial" in n or "helvetica" in n or "sans" in n:
        return "Arial"
    if "calibri" in n:
        return "Calibri"
    return "Arial"


def _cluster_chars_to_lines(chars: list, line_tol: float = 3.0) -> list[list[dict]]:
    if not chars:
        return []
    ordered = sorted(chars, key=lambda c: (round(c.get("top", 0), 1), c.get("x0", 0)))
    lines: list[list[dict]] = []
    current: list[dict] = []
    current_top = None
    for c in ordered:
        t = c.get("top", 0) or 0
        if current_top is None or abs(t - current_top) <= line_tol:
            current.append(c)
            if current_top is None:
                current_top = t
        else:
            if current:
                lines.append(sorted(current, key=lambda x: x.get("x0", 0)))
            current = [c]
            current_top = t
    if current:
        lines.append(sorted(current, key=lambda x: x.get("x0", 0)))
    return lines


def _line_to_runs(line_chars: list) -> list[dict]:
    """Merge chars with same style; insert spaces from horizontal gaps."""
    if not line_chars:
        return []
    runs: list[dict] = []
    buf: list[str] = []
    prev = None
    style_key = None

    def flush():
        nonlocal buf
        if not buf or prev is None:
            buf = []
            return
        font = prev.get("fontname") or ""
        runs.append(
            {
                "text": "".join(buf),
                "size": float(prev.get("size") or 11),
                "bold": _font_is_bold(font),
                "italic": _font_is_italic(font),
                "font": _map_font_name(font),
            }
        )
        buf = []

    for c in line_chars:
        ch = c.get("text") or ""
        if ch == "":
            continue
        key = (
            round(float(c.get("size") or 11), 1),
            _font_is_bold(c.get("fontname") or ""),
            _font_is_italic(c.get("fontname") or ""),
            _map_font_name(c.get("fontname") or ""),
        )
        if prev is not None:
            gap = (c.get("x0") or 0) - (prev.get("x1") or prev.get("x0") or 0)
            space_w = 0.25 * float(prev.get("size") or 11)
            if gap > space_w * 0.55 and not (buf and buf[-1].endswith(" ")) and ch != " ":
                buf.append(" ")
        if style_key is not None and key != style_key:
            flush()
        style_key = key
        buf.append(ch)
        prev = c
    flush()
    return runs


def _line_alignment(line_chars: list, page_width: float) -> str:
    if not line_chars or page_width <= 0:
        return "left"
    x0 = min(c.get("x0", 0) for c in line_chars)
    x1 = max(c.get("x1", c.get("x0", 0)) for c in line_chars)
    width = max(x1 - x0, 1)
    mid = (x0 + x1) / 2
    page_mid = page_width / 2
    if abs(mid - page_mid) < page_width * 0.12 and width < page_width * 0.75:
        return "center"
    if x0 > page_width * 0.45:
        return "right"
    return "left"


def _add_styled_page_to_doc(doc, page) -> str:
    """Apply font size / bold / italic / alignment from pdfplumber chars."""
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    chars = page.chars or []
    if not chars:
        t = page.extract_text(layout=True) or page.extract_text() or ""
        for line in (t or "").split("\n"):
            if line.strip():
                doc.add_paragraph(line.rstrip())
        return t or ""

    page_width = float(page.width or 612)
    align_map = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    preview_lines: list[str] = []

    for line_chars in _cluster_chars_to_lines(chars):
        runs = _line_to_runs(line_chars)
        if not runs:
            continue
        text_joined = "".join(r["text"] for r in runs).strip()
        if not text_joined:
            continue
        preview_lines.append(text_joined)

        align = _line_alignment(line_chars, page_width)
        max_size = max(r["size"] for r in runs)
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.space_before = Pt(1)
        p.alignment = align_map.get(align, WD_ALIGN_PARAGRAPH.LEFT)

        for r in runs:
            run = p.add_run(r["text"])
            run.font.name = r["font"]
            sz = r["size"]
            if max_size >= 18 and align == "center":
                sz = max(sz, 16)
            run.font.size = Pt(max(8, min(sz, 36)))
            run.bold = bool(r["bold"] or (max_size >= 20 and align == "center"))
            run.italic = bool(r["italic"])
            if text_joined.startswith("gsutil") or text_joined.startswith("gs://") or text_joined.startswith("cat "):
                run.font.name = "Consolas"

    return "\n".join(preview_lines)


def pdf_to_docx_with_images(src: Path, output_path: Path) -> Tuple[Path, str]:
    """
    Build DOCX from PDF: styled per-page text + embedded screenshots.
    Font size / weight / alignment approximated from PDF char metrics.
    """
    from docx import Document
    from docx.shared import Inches

    if output_path.suffix.lower() != ".docx":
        output_path = output_path.with_suffix(".docx")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        import pdfplumber
    except ImportError as e:
        raise RuntimeError("需要 pdfplumber 以还原字体样式: pip install pdfplumber") from e

    with tempfile.TemporaryDirectory(prefix="sk_pdfimg_") as tmp:
        work = Path(tmp)
        images = _extract_pdf_images(src, work / "img")

        doc = Document()
        preview_parts: list[str] = []

        with pdfplumber.open(str(src)) as pdf:
            n = len(pdf.pages)
            while len(images) < n:
                images.append([])

            for i, page in enumerate(pdf.pages):
                if i > 0:
                    doc.add_page_break()
                logger.info("styled page %s/%s", i + 1, n)
                preview_parts.append(_add_styled_page_to_doc(doc, page))

                for img_path in images[i]:
                    try:
                        doc.add_picture(str(img_path), width=Inches(5.8))
                        doc.add_paragraph("")
                    except Exception as e:
                        logger.warning("insert image failed %s: %s", img_path, e)

        doc.save(str(output_path))
        preview = "\n\n".join(preview_parts)
        preview = re.sub(r"\n{3,}", "\n\n", preview).strip()[:8000]
        logger.info("pdf→docx styled+images: %s bytes, pages=%s", output_path.stat().st_size, n)
        return output_path, preview


# ---------------------------------------------------------------------------
# Public entry
# ---------------------------------------------------------------------------

def convert_file(
    src_path: Path,
    source_format: str,
    target_format: str,
    output_dir: Path,
    base_name: str,
) -> Tuple[Path, str, bool, Optional[str]]:
    """
    Full conversion with PDF layout preservation and OCR for scans.

    Returns:
        (result_path, preview_text, is_scanned, quality_warning)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    source_format = (source_format or "unknown").lower()
    target_format = (target_format or "markdown").lower()
    provisional = output_dir / f"{base_name}_converted"

    if source_format == "pdf":
        scanned = is_scanned_pdf(src_path)
        warning = SCAN_WARNING if scanned else None

        # PDF → DOCX: dedicated path keeps screenshots / embedded images
        if target_format == "docx":
            try:
                result_path, preview = pdf_to_docx_with_images(src_path, provisional)
                return result_path, preview, scanned, warning
            except Exception as e:
                logger.warning("pdf_to_docx_with_images failed (%s); text-only fallback", e)

        content, kind, scanned2, warning2 = pdf_to_intermediate(src_path, target_format)
        scanned = scanned or scanned2
        warning = warning2 or warning
        preview = content[:8000] if content else ""

        if kind == "html":
            result_path = html_to_target(content, target_format, provisional)
        else:
            result_path = markdown_to_target(content, target_format, provisional)
        return result_path, preview, scanned, warning

    # Non-PDF: classic pipeline
    md_content = source_to_markdown(src_path, source_format)
    preview = md_content[:8000] if md_content else ""
    result_path = markdown_to_target(md_content, target_format, provisional)
    return result_path, preview, False, None
