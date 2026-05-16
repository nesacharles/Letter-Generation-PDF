import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent

API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int = int(os.getenv("API_PORT", "8000"))

LETTER_AGENT_MODEL: str = os.getenv("LETTER_AGENT_MODEL", "claude-opus-4-7")

_output_dir = os.getenv("OUTPUT_DIR", "output")
OUTPUT_DIR: Path = Path(_output_dir)
if not OUTPUT_DIR.is_absolute():
    OUTPUT_DIR = PROJECT_ROOT / OUTPUT_DIR
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WORK_DIR: Path = OUTPUT_DIR / "_work"
WORK_DIR.mkdir(parents=True, exist_ok=True)

# Default sample inputs used by GET /generate-letter/sample and
# `python main.py --once` when no paths are provided on the CLI.
SAMPLES_DIR: Path = PROJECT_ROOT / "samples"
DEFAULT_TEMPLATE_PATH: Path = SAMPLES_DIR / "Letter-Template.docx"
DEFAULT_XML_PATH: Path = SAMPLES_DIR / "sample_data.xml"
