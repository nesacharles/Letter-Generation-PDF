import base64
import re
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.agent.letter_agent import run_letter_agent
from app.config import (
    DEFAULT_TEMPLATE_PATH,
    DEFAULT_XML_PATH,
    OUTPUT_DIR,
    WORK_DIR,
)
from app.schemas import GenerateLetterRequest, GenerateLetterResponse
from app.services.template_service import fill_template
from app.services.xml_service import parse_xml_to_dict

app = FastAPI(
    title="Healthcare Letter Generation API",
    description=(
        "Accepts a Word template and an XML data payload, then uses a Claude "
        "AI agent to produce a print-ready PDF letter."
    ),
    version="1.0.0",
)


def _safe_id(value: Optional[str]) -> str:
    if not value:
        return uuid.uuid4().hex[:12]
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._-")
    return cleaned or uuid.uuid4().hex[:12]


def _stage_inputs(template_bytes: bytes, member_id: Optional[str]) -> tuple[Path, Path, Path, str]:
    job_id = uuid.uuid4().hex[:8]
    member_token = _safe_id(member_id)
    base = f"letter_{member_token}_{job_id}"

    template_path = WORK_DIR / f"{base}_template.docx"
    filled_path = WORK_DIR / f"{base}_filled.docx"
    pdf_path = OUTPUT_DIR / f"{base}.pdf"

    template_path.write_bytes(template_bytes)
    return template_path, filled_path, pdf_path, base


def _build_response(
    pdf_path: Path,
    filled: int,
    missing: list[str],
    agent_summary: Optional[str],
) -> GenerateLetterResponse:
    if not pdf_path.exists():
        raise HTTPException(
            status_code=500,
            detail=f"PDF was not produced at {pdf_path}. Agent summary: {agent_summary}",
        )
    return GenerateLetterResponse(
        status="ok",
        pdf_path=str(pdf_path),
        pdf_filename=pdf_path.name,
        placeholders_filled=filled,
        placeholders_missing=missing,
        agent_summary=agent_summary,
    )


@app.get("/")
def root() -> dict:
    return {
        "service": "Healthcare Letter Generation API",
        "status": "running",
        "endpoints": {
            "health": "GET /health",
            "generate_letter_json": "POST /generate-letter",
            "generate_letter_upload": "POST /generate-letter/upload",
            "generate_letter_sample": "GET /generate-letter/sample",
            "download_letter": "GET /letters/{filename}",
            "docs": "GET /docs",
        },
        "sample_inputs": {
            "template": str(DEFAULT_TEMPLATE_PATH),
            "xml_data": str(DEFAULT_XML_PATH),
        },
    }


@app.get("/generate-letter/sample", response_model=GenerateLetterResponse)
def generate_letter_from_samples(member_id: Optional[str] = None) -> GenerateLetterResponse:
    """Run the full pipeline using the bundled sample template and XML.

    Reads:
      - samples/Letter-Template.docx
      - samples/sample_data.xml
    """
    if not DEFAULT_TEMPLATE_PATH.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Sample template missing: {DEFAULT_TEMPLATE_PATH}",
        )
    if not DEFAULT_XML_PATH.exists():
        raise HTTPException(
            status_code=500,
            detail=f"Sample XML missing: {DEFAULT_XML_PATH}",
        )

    template_bytes = DEFAULT_TEMPLATE_PATH.read_bytes()
    xml_data = DEFAULT_XML_PATH.read_text(encoding="utf-8")
    return _run_pipeline(template_bytes, xml_data, member_id or "sample")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/generate-letter", response_model=GenerateLetterResponse)
def generate_letter_json(payload: GenerateLetterRequest) -> GenerateLetterResponse:
    """Generate a letter PDF from a base64 Word template and an XML string."""
    try:
        template_bytes = base64.b64decode(payload.word_template_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"word_template_base64 is not valid base64: {exc}") from exc

    return _run_pipeline(template_bytes, payload.xml_data, payload.member_id)


@app.post("/generate-letter/upload", response_model=GenerateLetterResponse)
async def generate_letter_upload(
    word_template: UploadFile = File(..., description="Word template (.docx)"),
    xml_data: str = Form(..., description="Raw XML data payload"),
    member_id: Optional[str] = Form(default=None),
) -> GenerateLetterResponse:
    """Multipart variant: upload the .docx as a file and pass XML as a form field."""
    template_bytes = await word_template.read()
    if not template_bytes:
        raise HTTPException(status_code=400, detail="Uploaded Word template is empty")
    return _run_pipeline(template_bytes, xml_data, member_id)


@app.get("/letters/{filename}")
def download_letter(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    pdf_path = OUTPUT_DIR / safe_name
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Letter PDF not found")
    return FileResponse(path=str(pdf_path), media_type="application/pdf", filename=safe_name)


def _run_pipeline(template_bytes: bytes, xml_data: str, member_id: Optional[str]) -> GenerateLetterResponse:
    template_path, filled_path, pdf_path, _ = _stage_inputs(template_bytes, member_id)

    try:
        parse_xml_to_dict(xml_data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        agent_summary = run_letter_agent(
            template_path=str(template_path),
            xml_data=xml_data,
            filled_docx_path=str(filled_path),
            pdf_path=str(pdf_path),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent failure: {exc}") from exc

    if pdf_path.exists():
        filled, missing = _count_placeholders(template_path, xml_data)
        return _build_response(pdf_path, filled, missing, agent_summary)

    # Fallback path: agent failed silently. Run the deterministic pipeline so
    # the caller still gets a PDF and a clear error trail.
    values = parse_xml_to_dict(xml_data)
    filled, missing = fill_template(template_path, values, filled_path)
    from app.services.pdf_service import PdfConversionError, convert_docx_to_pdf

    try:
        convert_docx_to_pdf(filled_path, pdf_path)
    except PdfConversionError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return _build_response(pdf_path, filled, missing, agent_summary)


def _count_placeholders(template_path: Path, xml_data: str) -> tuple[int, list[str]]:
    """Re-run a dry parse to report fill stats consistently to the caller."""
    values = parse_xml_to_dict(xml_data)
    from app.services.template_service import PLACEHOLDER_PATTERNS
    from docx import Document

    doc = Document(str(template_path))
    filled = 0
    missing: set[str] = set()
    for paragraph in doc.paragraphs:
        for pattern in PLACEHOLDER_PATTERNS:
            for match in pattern.finditer(paragraph.text):
                tag = match.group(1)
                if tag in values:
                    filled += 1
                else:
                    missing.add(tag)
    return filled, sorted(missing)
