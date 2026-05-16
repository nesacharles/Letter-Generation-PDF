"""Tools exposed to the Google ADK letter agent.

Each function below is registered with the agent as a callable tool. They are
plain Python functions with typed signatures so the ADK can advertise them to
the model. All paths are passed as strings so they round-trip cleanly through
the model's tool-call schema.
"""

from pathlib import Path
from typing import Dict, List

from app.services.pdf_service import PdfConversionError, convert_docx_to_pdf
from app.services.template_service import fill_template
from app.services.xml_service import parse_xml_to_dict


def parse_xml_data(xml_data: str) -> dict:
    """Parse the XML payload into a flat mapping of element tag to text value.

    Args:
        xml_data: The raw XML string sent from the FastAPI endpoint.

    Returns:
        A dict with `status`, `count`, and `values` (tag -> text).
    """
    try:
        values = parse_xml_to_dict(xml_data)
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}
    return {"status": "ok", "count": len(values), "values": values}


def fill_word_template(template_path: str, values: Dict[str, str], output_docx_path: str) -> dict:
    """Replace placeholders in a Word template with XML values.

    Args:
        template_path: Absolute path to the source .docx template.
        values: Mapping of placeholder name (XML element tag) to text value.
        output_docx_path: Absolute path where the filled .docx should be written.

    Returns:
        A dict with `status`, `filled` count, `missing` tags, and `output_path`.
    """
    template = Path(template_path)
    if not template.exists():
        return {"status": "error", "error": f"Template not found: {template_path}"}

    output = Path(output_docx_path)
    try:
        filled, missing = fill_template(template, values, output)
    except Exception as exc:  # pragma: no cover
        return {"status": "error", "error": f"Failed to fill template: {exc}"}

    return {
        "status": "ok",
        "filled": filled,
        "missing": missing,
        "output_path": str(output),
    }


def generate_pdf(docx_path: str, pdf_path: str) -> dict:
    """Convert a filled .docx letter into a print-ready PDF.

    Args:
        docx_path: Absolute path to the filled .docx file.
        pdf_path: Absolute path where the resulting PDF should be saved.

    Returns:
        A dict with `status` and `pdf_path`, or `status=error` with details.
    """
    docx = Path(docx_path)
    if not docx.exists():
        return {"status": "error", "error": f"docx not found: {docx_path}"}

    pdf = Path(pdf_path)
    try:
        convert_docx_to_pdf(docx, pdf)
    except PdfConversionError as exc:
        return {"status": "error", "error": str(exc)}

    return {"status": "ok", "pdf_path": str(pdf)}


TOOL_FUNCTIONS: List = [parse_xml_data, fill_word_template, generate_pdf]
