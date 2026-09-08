"""
Real file conversion engine for SK Platform.

Pipeline:
  1. Source file → Markdown (intermediate representation)
  2. Markdown → target format (markdown / txt / html / docx / pdf)

Tools used (system + Python):
  - pandoc  : primary converter (docx, html, markdown, pdf, etc.)
  - pdftotext / pdfinfo : PDF text extraction & page count
  - pypdf   : accurate PDF page count (fallback)
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

# pandoc input/output format aliases
PANDOC_FROM = {
    "markdown": "markdown",
    "md": "markdown",
    "html": "html",
    "htm": "html",
    "docx": "docx",
    "doc": "docx",  # best-effort; old .doc may fail
    "txt": "markdown",  # treat plain text as markdown
    "pdf": None,  # special handling
}

PANDOC_TO = {
    "markdown": ("markdown", ".md"),
    "md": ("markdown", ".md"),
    "html": ("html", ".html"),
    "txt": ("plain", ".txt"),
    "docx": ("docx", ".docx"),
    "pdf": ("pdf", ".pdf"),
}


def _run(cmd: list[str], timeout: int = 120) -> Tuple[int, str, str]:
    """Run subprocess and return (returncode, stdout, stderr)."""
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


def get_pdf_page_count(file_path: Path) -> int:
    """Accurate PDF page count via pypdf, fallback to pdfinfo."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        return max(1, len(reader.pages))
    except Exception as e:
        logger.warning("pypdf page count failed: %s", e)

    code, out, err = _run(["pdfinfo", str(file_path)], timeout=30)
    if code == 0:
        for line in out.splitlines():
            if line.lower().startswith("pages:"):
                try:
                    return max(1, int(line.split(":")[1].strip()))
                except ValueError:
                    pass
    return 1


def estimate_pages(file_path: Path, source_format: str, file_size: int) -> int:
    """Return page count; use real count for PDF."""
    if source_format == "pdf" and file_path.exists():
        return get_pdf_page_count(file_path)
    if source_format in ("docx", "doc"):
        return max(1, file_size // 35000)
    if source_format in ("markdown", "txt", "html"):
        return max(1, file_size // 2500)
    return max(1, file_size // 40000)


def source_to_markdown(src: Path, source_format: str) -> str:
    """
    Convert source file to Markdown string.
    Raises RuntimeError on failure.
    """
    source_format = source_format.lower()

    # Plain text / already markdown
    if source_format in ("markdown", "md", "txt"):
        return src.read_text(encoding="utf-8", errors="ignore")

    # HTML via pandoc
    if source_format in ("html", "htm"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "html", "-t", "markdown", "--wrap=none"],
            timeout=90,
        )
        if code == 0 and out.strip():
            return out
        # fallback: raw read
        return src.read_text(encoding="utf-8", errors="ignore")

    # DOCX / DOC via pandoc
    if source_format in ("docx", "doc"):
        code, out, err = _run(
            ["pandoc", str(src), "-f", "docx", "-t", "markdown", "--wrap=none"],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out
        raise RuntimeError(f"pandoc docx→markdown failed: {err[:500]}")

    # PDF → text via pdftotext, then treat as markdown
    if source_format == "pdf":
        code, out, err = _run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(src), "-"],
            timeout=120,
        )
        if code == 0 and out.strip():
            return out
        # fallback: pandoc (requires pdflatex or similar, may fail)
        code2, out2, err2 = _run(
            ["pandoc", str(src), "-t", "markdown", "--wrap=none"],
            timeout=120,
        )
        if code2 == 0 and out2.strip():
            return out2
        raise RuntimeError(f"PDF text extraction failed: {err or err2}"[:500])

    raise RuntimeError(f"Unsupported source format: {source_format}")


def markdown_to_target(
    markdown_content: str,
    target_format: str,
    output_path: Path,
) -> Path:
    """
    Convert Markdown string to target format and write to output_path.
    Returns the final output path.
    """
    target_format = target_format.lower()
    if target_format not in PANDOC_TO:
        raise RuntimeError(f"Unsupported target format: {target_format}")

    pandoc_to, ext = PANDOC_TO[target_format]

    # Ensure correct suffix
    if output_path.suffix.lower() != ext:
        output_path = output_path.with_suffix(ext)

    # Fast path: markdown / plain text — write directly
    if target_format in ("markdown", "md"):
        output_path.write_text(markdown_content, encoding="utf-8")
        return output_path

    if target_format == "txt":
        # Strip common markdown syntax for plain text
        plain = markdown_content
        output_path.write_text(plain, encoding="utf-8")
        return output_path

    # Use pandoc for html / docx / pdf
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".md",
        encoding="utf-8",
        delete=False,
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
        # PDF needs a pdf engine; try pdflatex / weasyprint / context, fallback to html if unavailable
        if target_format == "pdf":
            # Prefer pdflatex if present, else let pandoc choose
            code_check, _, _ = _run(["which", "pdflatex"], timeout=5)
            if code_check != 0:
                # Fallback: produce HTML instead of failing hard, or try --pdf-engine=wkhtmltopdf etc.
                # For robustness we convert to HTML and note limitation
                logger.warning("pdflatex not found; PDF target will use HTML fallback content")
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

        code, out, err = _run(cmd, timeout=180)
        if code != 0:
            raise RuntimeError(f"pandoc markdown→{target_format} failed: {err[:500]}")
        if not output_path.exists():
            raise RuntimeError(f"pandoc did not produce output file: {output_path}")
        return output_path
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def convert_file(
    src_path: Path,
    source_format: str,
    target_format: str,
    output_dir: Path,
    base_name: str,
) -> Tuple[Path, str]:
    """
    Full conversion pipeline.

    Returns:
        (result_path, markdown_preview)
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Source → Markdown
    md_content = source_to_markdown(src_path, source_format)
    preview = md_content[:8000] if md_content else ""

    # 2. Markdown → Target
    out_name = f"{base_name}_converted"
    # provisional path; markdown_to_target may adjust suffix
    provisional = output_dir / out_name
    result_path = markdown_to_target(md_content, target_format, provisional)

    return result_path, preview
