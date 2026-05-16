import re
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from docx import Document
from docx.document import Document as DocxDocument
from docx.table import _Cell
from docx.text.paragraph import Paragraph

# Supported placeholder styles. The element name from the XML must appear inside
# the braces / angle markers. Examples that all resolve to the `MemberName` tag:
#   {MemberName}
#   {{MemberName}}
#   <MemberName/>
PLACEHOLDER_PATTERNS: Tuple[re.Pattern, ...] = (
    re.compile(r"\{\{\s*([A-Za-z_][\w\-:.]*)\s*\}\}"),
    re.compile(r"\{\s*([A-Za-z_][\w\-:.]*)\s*\}"),
    re.compile(r"<\s*([A-Za-z_][\w\-:.]*)\s*/\s*>"),
)


def _iter_paragraphs(doc: DocxDocument) -> Iterable[Paragraph]:
    yield from doc.paragraphs
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from _iter_cell_paragraphs(cell)
    for section in doc.sections:
        if section.header is not None:
            yield from section.header.paragraphs
        if section.footer is not None:
            yield from section.footer.paragraphs


def _iter_cell_paragraphs(cell: _Cell) -> Iterable[Paragraph]:
    yield from cell.paragraphs
    for table in cell.tables:
        for row in table.rows:
            for nested in row.cells:
                yield from _iter_cell_paragraphs(nested)


def _replace_in_paragraph(paragraph: Paragraph, values: Dict[str, str]) -> Tuple[int, List[str]]:
    """Replace placeholders inside a paragraph. Returns (filled_count, missing_tags).

    Runs in python-docx can split a placeholder across multiple runs, so we work
    on the joined paragraph text and rewrite it back into the first run when a
    substitution occurs. This loses inline run-level formatting only for
    paragraphs that contain a substitution, which is acceptable for letters.
    """
    text = paragraph.text
    if not text:
        return 0, []

    filled = 0
    missing: List[str] = []

    def _sub(match: re.Match) -> str:
        nonlocal filled
        tag = match.group(1)
        if tag in values:
            filled += 1
            return values[tag]
        missing.append(tag)
        return match.group(0)

    new_text = text
    for pattern in PLACEHOLDER_PATTERNS:
        new_text = pattern.sub(_sub, new_text)

    if new_text != text:
        if paragraph.runs:
            paragraph.runs[0].text = new_text
            for run in paragraph.runs[1:]:
                run.text = ""
        else:
            paragraph.add_run(new_text)

    return filled, missing


def fill_template(template_path: Path, values: Dict[str, str], output_path: Path) -> Tuple[int, List[str]]:
    """Fill placeholders in a .docx with values and save to output_path.

    Returns the number of placeholders filled and a de-duplicated list of
    placeholder tags that were referenced in the template but not found in the
    XML data.
    """
    doc = Document(str(template_path))
    total_filled = 0
    all_missing: List[str] = []

    for paragraph in _iter_paragraphs(doc):
        filled, missing = _replace_in_paragraph(paragraph, values)
        total_filled += filled
        all_missing.extend(missing)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))

    unique_missing = sorted(set(all_missing))
    return total_filled, unique_missing
