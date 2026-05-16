import shutil
import subprocess
from pathlib import Path


class PdfConversionError(RuntimeError):
    pass


def convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> Path:
    """Convert a .docx file to PDF.

    Tries `docx2pdf` first (Word on macOS/Windows), then falls back to a
    headless LibreOffice install if available. Raises PdfConversionError if
    neither path works so the agent can surface a clear error.
    """
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        from docx2pdf import convert as docx2pdf_convert

        docx2pdf_convert(str(docx_path), str(pdf_path))
        if pdf_path.exists():
            return pdf_path
    except Exception as docx2pdf_error:  # pragma: no cover - depends on env
        last_error: Exception = docx2pdf_error
    else:
        last_error = PdfConversionError("docx2pdf did not produce a PDF file")

    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        result = subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(pdf_path.parent),
                str(docx_path),
            ],
            capture_output=True,
            text=True,
        )
        produced = pdf_path.parent / (docx_path.stem + ".pdf")
        if result.returncode == 0 and produced.exists():
            if produced != pdf_path:
                produced.replace(pdf_path)
            return pdf_path
        last_error = PdfConversionError(
            f"LibreOffice conversion failed: {result.stderr.strip() or result.stdout.strip()}"
        )

    raise PdfConversionError(
        f"Could not convert {docx_path.name} to PDF. "
        "Install Microsoft Word (for docx2pdf) or LibreOffice (`soffice`). "
        f"Last error: {last_error}"
    )
