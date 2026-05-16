from typing import Optional

from pydantic import BaseModel, Field


class GenerateLetterRequest(BaseModel):
    """JSON request body for the /generate-letter endpoint.

    The Word template is sent as base64-encoded .docx bytes; the XML payload
    is the raw XML string whose element tags match placeholders in the template.
    """

    member_id: Optional[str] = Field(
        default=None,
        description="Optional member identifier used to name the output file.",
    )
    word_template_base64: str = Field(
        ...,
        description="Base64 encoded contents of the .docx Word template.",
    )
    xml_data: str = Field(
        ...,
        description="Raw XML string. Element tags map to template placeholders.",
    )


class GenerateLetterResponse(BaseModel):
    status: str
    pdf_path: str
    pdf_filename: str
    placeholders_filled: int
    placeholders_missing: list[str] = Field(default_factory=list)
    agent_summary: Optional[str] = None
