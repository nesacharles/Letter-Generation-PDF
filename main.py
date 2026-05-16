"""Console entry point for the Healthcare Letter Generation service.

Usage:
    python main.py                     # start the FastAPI server
    python main.py --once <tmpl> <xml> # one-shot CLI generation (no server)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

from app.config import (
    API_HOST,
    API_PORT,
    DEFAULT_TEMPLATE_PATH,
    DEFAULT_XML_PATH,
    OUTPUT_DIR,
)


def _serve() -> None:
    print(f"Starting Healthcare Letter Generation API on {API_HOST}:{API_PORT}")
    print(f"Generated PDFs will be written to: {OUTPUT_DIR}")
    uvicorn.run("app.api:app", host=API_HOST, port=API_PORT, reload=False)


def _generate_once(template_path: Path, xml_path: Path, member_id: str | None) -> int:
    from app.agent.letter_agent import run_letter_agent

    if not template_path.exists():
        print(f"Template not found: {template_path}", file=sys.stderr)
        return 2
    if not xml_path.exists():
        print(f"XML data file not found: {xml_path}", file=sys.stderr)
        return 2

    member = member_id or template_path.stem
    filled_docx = OUTPUT_DIR / "_work" / f"{member}_filled.docx"
    pdf_path = OUTPUT_DIR / f"{member}.pdf"

    xml_data = xml_path.read_text(encoding="utf-8")
    summary = run_letter_agent(
        template_path=str(template_path),
        xml_data=xml_data,
        filled_docx_path=str(filled_docx),
        pdf_path=str(pdf_path),
    )

    if not pdf_path.exists():
        print(f"Agent did not produce a PDF. Summary: {summary}", file=sys.stderr)
        return 1

    print(f"PDF generated: {pdf_path}")
    print(f"Agent summary: {summary}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Healthcare Letter Generation console")
    parser.add_argument(
        "--once",
        nargs="*",
        metavar=("TEMPLATE_DOCX", "XML_FILE"),
        help=(
            "Run a single generation locally without starting the API server. "
            "If no paths are given, falls back to samples/Letter-Template.docx "
            "and samples/sample_data.xml."
        ),
    )
    parser.add_argument(
        "--member-id",
        default=None,
        help="Optional member id used to name the output PDF.",
    )
    args = parser.parse_args()

    if args.once is not None:
        if len(args.once) == 0:
            template_path = DEFAULT_TEMPLATE_PATH
            xml_path = DEFAULT_XML_PATH
        elif len(args.once) == 2:
            template_path = Path(args.once[0]).expanduser().resolve()
            xml_path = Path(args.once[1]).expanduser().resolve()
        else:
            parser.error("--once takes either 0 or 2 paths (template + xml)")
        return _generate_once(template_path, xml_path, args.member_id)

    _serve()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
