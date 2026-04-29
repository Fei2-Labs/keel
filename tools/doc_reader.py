"""Extract plain text from binary document formats.

Each function returns a markdown string. The caller writes it as a
companion .md file so Keel never needs to re-read the original binary.
"""
from __future__ import annotations

from pathlib import Path


def read_pdf(path: Path) -> str:
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            tables = page.extract_tables() or []
            section = f"## Page {i}\n\n{text}" if text else f"## Page {i}\n\n*(no text)*"
            for table in tables:
                rows = [row for row in table if row]
                if not rows:
                    continue
                header = "| " + " | ".join(c or "" for c in rows[0]) + " |"
                sep = "| " + " | ".join("---" for _ in rows[0]) + " |"
                body = "\n".join("| " + " | ".join(c or "" for c in r) + " |" for r in rows[1:])
                section += f"\n\n{header}\n{sep}\n{body}"
            parts.append(section)
    return "\n\n".join(parts)


def read_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    parts: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name or "").lower()
        if "heading 1" in style:
            parts.append(f"# {text}")
        elif "heading 2" in style:
            parts.append(f"## {text}")
        elif "heading 3" in style:
            parts.append(f"### {text}")
        elif "list" in style:
            parts.append(f"- {text}")
        else:
            parts.append(text)
    for table in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        if not rows:
            continue
        header = "| " + " | ".join(rows[0]) + " |"
        sep = "| " + " | ".join("---" for _ in rows[0]) + " |"
        body = "\n".join("| " + " | ".join(r) + " |" for r in rows[1:])
        parts.append(f"\n{header}\n{sep}\n{body}")
    return "\n\n".join(parts)


def read_xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(str(path), read_only=True, data_only=True)
    parts: list[str] = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        section = f"## {sheet}\n"
        header = rows[0]
        section += "| " + " | ".join(str(c) if c is not None else "" for c in header) + " |\n"
        section += "| " + " | ".join("---" for _ in header) + " |\n"
        for row in rows[1:]:
            section += "| " + " | ".join(str(c) if c is not None else "" for c in row) + " |\n"
        parts.append(section)
    wb.close()
    return "\n\n".join(parts)


def read_pptx(path: Path) -> str:
    from pptx import Presentation

    prs = Presentation(str(path))
    parts: list[str] = []
    for i, slide in enumerate(prs.slides, 1):
        lines = [f"## Slide {i}"]
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        lines.append(text)
            if shape.has_table:
                rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                if rows:
                    lines.append("| " + " | ".join(rows[0]) + " |")
                    lines.append("| " + " | ".join("---" for _ in rows[0]) + " |")
                    for r in rows[1:]:
                        lines.append("| " + " | ".join(r) + " |")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


# Extension → reader mapping
READERS = {
    ".pdf": read_pdf,
    ".docx": read_docx,
    ".doc": read_docx,   # best-effort; won't work for old .doc format
    ".xlsx": read_xlsx,
    ".xls": read_xlsx,
    ".pptx": read_pptx,
    ".ppt": read_pptx,
}


def extract_text(path: Path) -> str | None:
    """Extract text from a binary document. Returns markdown string or None."""
    reader = READERS.get(path.suffix.lower())
    if not reader:
        return None
    try:
        return reader(path)
    except Exception as e:
        return f"*(extraction failed: {e})*"
