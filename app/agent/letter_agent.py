"""Claude API agent that orchestrates letter generation using tool use.

The agent receives a single user message containing the paths the FastAPI
layer wrote to disk (template .docx, XML file, target filenames) and calls
the registered tools in sequence: parse XML, fill the Word template, then
generate the PDF.
"""

from __future__ import annotations

import json

import anthropic

from app.config import LETTER_AGENT_MODEL
from app.agent.tools import parse_xml_data, fill_word_template, generate_pdf

_TOOL_FUNCTIONS = {
    "parse_xml_data": parse_xml_data,
    "fill_word_template": fill_word_template,
    "generate_pdf": generate_pdf,
}

_TOOLS = [
    {
        "name": "parse_xml_data",
        "description": (
            "Parse the XML payload into a flat mapping of element tag to text value. "
            "Returns a dict with status, count, and values."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "xml_data": {
                    "type": "string",
                    "description": "The raw XML string to parse.",
                }
            },
            "required": ["xml_data"],
        },
    },
    {
        "name": "fill_word_template",
        "description": (
            "Replace placeholders in a Word template with XML values. "
            "Returns a dict with status, filled count, missing tags, and output_path."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "template_path": {
                    "type": "string",
                    "description": "Absolute path to the source .docx template.",
                },
                "values": {
                    "type": "object",
                    "description": "Mapping of placeholder name to text value.",
                    "additionalProperties": {"type": "string"},
                },
                "output_docx_path": {
                    "type": "string",
                    "description": "Absolute path where the filled .docx should be written.",
                },
            },
            "required": ["template_path", "values", "output_docx_path"],
        },
    },
    {
        "name": "generate_pdf",
        "description": (
            "Convert a filled .docx letter into a print-ready PDF. "
            "Returns a dict with status and pdf_path."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "docx_path": {
                    "type": "string",
                    "description": "Absolute path to the filled .docx file.",
                },
                "pdf_path": {
                    "type": "string",
                    "description": "Absolute path where the resulting PDF should be saved.",
                },
            },
            "required": ["docx_path", "pdf_path"],
        },
    },
]

_SYSTEM_PROMPT = """
You are a healthcare letter-generation agent. Your job is to turn a Word
template plus an XML data payload into a print-ready PDF letter for a member.

You will receive a user message containing absolute file paths:
  - template_path: the source .docx template containing placeholders
  - xml_data: the raw XML string with member-specific values
  - filled_docx_path: where to write the placeholder-filled .docx
  - pdf_path: where to write the final PDF

Follow these steps strictly, calling one tool at a time:
  1. Call `parse_xml_data(xml_data)` to convert the XML into a flat
     {tag: value} dictionary. Stop and report the error if status != "ok".
  2. Call `fill_word_template(template_path, values, filled_docx_path)` using
     the values from step 1. Report any missing placeholders.
  3. Call `generate_pdf(filled_docx_path, pdf_path)` to produce the PDF.

After all three steps succeed, reply with a short one-line summary that
includes the number of placeholders filled, the list of missing placeholders
(or "none"), and the final pdf path. If any step fails, stop immediately and
return the error verbatim. Do not invent values or alter the template content
beyond the placeholder substitutions.
""".strip()


def _execute_tool(tool_name: str, tool_input: dict) -> str:
    func = _TOOL_FUNCTIONS.get(tool_name)
    if func is None:
        return json.dumps({"status": "error", "error": f"Unknown tool: {tool_name}"})
    result = func(**tool_input)
    return json.dumps(result)


def _run_agent(prompt: str) -> str:
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": prompt}]

    while True:
        response = client.messages.create(
            model=LETTER_AGENT_MODEL,
            max_tokens=4096,
            system=_SYSTEM_PROMPT,
            tools=_TOOLS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            return "".join(
                block.text for block in response.content if block.type == "text"
            )

        if response.stop_reason != "tool_use":
            return f"Unexpected stop reason: {response.stop_reason}"

        messages.append({"role": "assistant", "content": response.content})

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = _execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        messages.append({"role": "user", "content": tool_results})


def run_letter_agent(
    template_path: str,
    xml_data: str,
    filled_docx_path: str,
    pdf_path: str,
) -> str:
    """Synchronous wrapper used by the FastAPI handler."""
    prompt = (
        "Generate a member letter using the following inputs.\n\n"
        f"template_path: {template_path}\n"
        f"filled_docx_path: {filled_docx_path}\n"
        f"pdf_path: {pdf_path}\n\n"
        "xml_data:\n"
        f"{xml_data}\n"
    )
    return _run_agent(prompt)
