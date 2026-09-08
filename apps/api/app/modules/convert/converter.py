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
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except subprocess.TimeoutExpired:
        return -1, "", "command timeout"
    except FileNotFoundError as e:
        return -1, "", str(e)


def _which(name: str) -> Optional[str]:
    return shutil.which(name)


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


def _pdf_tables_markdown(src: Path) -> str:
    """Extract tables via pdfplumber and return Markdown tables."""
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


def _pdf_to_text_layout(src: Path) -> str:
    code, out, err = _run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(src), "-"],
        timeout=120,
    )
    if code == 0 and out.strip():
        return out
    logger.warning("pdftotext -layout failed: %s", err[:300] if err else "")
    return ""


def _html_to_markdown(html: str) -> str:
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".html", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(html)
        tmp_path = Path(tmp.name)
    try:
        code, out, err = _run(
            [
                "pandoc",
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


def pdf_to_intermediate(src: Path, target_format: str) -> Tuple[str, str]:
    """
    Convert PDF to intermediate content.

    Returns:
        (content, intermediate_kind) where intermediate_kind is 'html' or 'markdown'
    Prefer HTML when target is html (max layout fidelity).
    Otherwise produce Markdown enriched with tables.
    """
    with tempfile.TemporaryDirectory(prefix="sk_pdf_") as tmp:
        work = Path(tmp)
        html_path = _pdf_to_html_pdftohtml(src, work)
        tables_md = _pdf_tables_markdown(src)

        if html_path and html_path.exists():
            html_content = html_path.read_text(encoding="utf-8", errors="ignore")
            # When target is HTML, return HTML directly for best layout
            if target_format == "html":
                if tables_md:
                    # Append tables section for data completeness
                    html_content += (
                        "\n<section id=\"extracted-tables\">\n"
                        "<h2>Extracted Tables</h2>\n"
                        f"<pre>{_escape_html(tables_md)}</pre>\n"
                        "</section>\n"
                    )
                return html_content, "html"

            # Otherwise convert HTML → Markdown (keeps headings/lists better than plain text)
            md = _html_to_markdown(html_content)
            if tables_md:
                md = md.rstrip() + "\n\n## Extracted Tables\n" + tables_md
            if md.strip():
                return md, "markdown"

        # Fallback: layout text
        text = _pdf_to_text_layout(src)
        if tables_md:
            text = text.rstrip() + "\n\n## Extracted Tables\n" + tables_md
        if text.strip():
            return text, "markdown"

        # Last resort: pandoc
        code, out, err = _run(
            ["pandoc", str(src), "-t", "markdown", "--wrap=none"],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out, "markdown"

        raise RuntimeError(
            f"PDF extraction failed (pdftohtml/pdftotext/pandoc): {err[:400] if err else 'unknown'}"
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
        content, kind = pdf_to_intermediate(src, target_format="markdown")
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

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".md", encoding="utf-8", delete=False
    ) as tmp:
        tmp.write(markdown_content)
        tmp_path = Path(tmp.name)

    try:
        cmd = [
            "pandoc",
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
                # No LaTeX engine: fall back to standalone HTML rather than fail
                logger.warning("No LaTeX PDF engine found; falling back to HTML")
                output_path = output_path.with_suffix(".html")
                cmd = [
                    "pandoc",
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
            raise RuntimeError(f"pandoc markdown→{target_format} failed: {err[:500]}")
        if not output_path.exists():
            raise RuntimeError(f"pandoc did not produce output: {output_path}")
        return output_path
    finally:
        tmp_path.unlink(missing_ok=True)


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
# Public entry
# ---------------------------------------------------------------------------

def convert_file(
    src_path: Path,
    source_format: str,
    target_format: str,
    output_dir: Path,
    base_name: str,
) -> Tuple[Path, str]:
    """
    Full conversion with PDF layout preservation.

    Returns:
        (result_path, preview_text)
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    source_format = (source_format or "unknown").lower()
    target_format = (target_format or "markdown").lower()
    provisional = output_dir / f"{base_name}_converted"

    if source_format == "pdf":
        content, kind = pdf_to_intermediate(src_path, target_format)
        preview = content[:8000] if content else ""

        if kind == "html":
            result_path = html_to_target(content, target_format, provisional)
        else:
            result_path = markdown_to_target(content, target_format, provisional)
        return result_path, preview

    # Non-PDF: classic pipeline
    md_content = source_to_markdown(src_path, source_format)
    preview = md_content[:8000] if md_content else ""
    result_path = markdown_to_target(md_content, target_format, provisional)
    return result_path, preview
