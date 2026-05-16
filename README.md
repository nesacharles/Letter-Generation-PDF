# Healthcare Letter Generation

Console + FastAPI service that uses a **Google ADK** agent to merge an XML
data payload into a Word (`.docx`) template and produce a print-ready PDF
letter for a member.

## Architecture

```
FastAPI request ──▶ Letter pipeline ──▶ Google ADK Agent
   (template + xml)                       │
                                          ├─ parse_xml_data       (tool)
                                          ├─ fill_word_template   (tool)
                                          └─ generate_pdf         (tool)
                                          │
                                          ▼
                                    output/letter_*.pdf
```

- **FastAPI** receives the `.docx` Word template and the XML data, stages them
  on disk, then hands the paths to the ADK agent.
- **Google ADK agent** (`app/agent/letter_agent.py`) is an `LlmAgent` (Gemini
  by default) that runs three Python tools in order: parse XML → fill template
  → generate PDF.
- **Services** (`app/services/`) are pure Python so the agent's tools stay
  thin and deterministic — the agent orchestrates, it does not hallucinate
  content.

## Project layout

```
HealthCare-Letter-Generation/
├── main.py                       # Console entry point
├── requirements.txt
├── .env.example
├── samples/
│   └── sample_data.xml
├── output/                       # Generated PDFs land here
└── app/
    ├── api.py                    # FastAPI app + endpoints
    ├── config.py                 # Env-driven settings
    ├── schemas.py                # Pydantic request/response models
    ├── agent/
    │   ├── letter_agent.py       # Google ADK LlmAgent + Runner
    │   └── tools.py              # Tool functions exposed to the agent
    └── services/
        ├── xml_service.py        # XML → flat {tag: value} dict
        ├── template_service.py   # .docx placeholder substitution
        └── pdf_service.py        # docx → pdf (docx2pdf / LibreOffice)
```

## Placeholder syntax in the Word template

Inside the `.docx`, write placeholders using **the XML element tag name** in
any of these forms:

- `{MemberName}`
- `{{MemberName}}`
- `<MemberName/>`

Given the sample XML element `<MemberName>Jane Doe</MemberName>`, all three
forms above will be replaced with `Jane Doe` in the rendered letter.

## Setup

```bash
cd HealthCare-Letter-Generation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: set GOOGLE_API_KEY
```

PDF conversion requires either:
- **Microsoft Word** installed (used by `docx2pdf` on macOS/Windows), or
- **LibreOffice** on PATH (`soffice` / `libreoffice`) — works headless on Linux.

## Run the API

```bash
python main.py
# → starts uvicorn on API_HOST:API_PORT (default 0.0.0.0:8000)
```

### Endpoints

| Method | Path                          | Purpose                                  |
| ------ | ----------------------------- | ---------------------------------------- |
| GET    | `/health`                     | Liveness probe                           |
| POST   | `/generate-letter`            | JSON: base64 template + XML string       |
| POST   | `/generate-letter/upload`     | Multipart: file upload + XML form field  |
| GET    | `/letters/{filename}`         | Download a previously generated PDF      |

### Example: JSON request

```bash
TEMPLATE_B64=$(base64 -i samples/letter_template.docx)
XML=$(cat samples/sample_data.xml)

curl -sS -X POST http://localhost:8000/generate-letter \
  -H "Content-Type: application/json" \
  -d "$(jq -n --arg t "$TEMPLATE_B64" --arg x "$XML" --arg m "M-00012345" \
        '{member_id:$m, word_template_base64:$t, xml_data:$x}')"
```

### Example: multipart upload

```bash
curl -sS -X POST http://localhost:8000/generate-letter/upload \
  -F "word_template=@samples/letter_template.docx" \
  -F "xml_data=<samples/sample_data.xml" \
  -F "member_id=M-00012345"
```

Response:

```json
{
  "status": "ok",
  "pdf_path": "/.../output/letter_M-00012345_ab12cd34.pdf",
  "pdf_filename": "letter_M-00012345_ab12cd34.pdf",
  "placeholders_filled": 13,
  "placeholders_missing": [],
  "agent_summary": "Filled 13 placeholders, none missing, pdf at /.../letter_M-00012345_ab12cd34.pdf"
}
```

## One-shot CLI mode (no server)

Useful for batch jobs and CI smoke tests:

```bash
python main.py --once samples/letter_template.docx samples/sample_data.xml \
    --member-id M-00012345
```

## How the agent is wired

`app/agent/letter_agent.py` builds an `LlmAgent` with three registered tools
(`parse_xml_data`, `fill_word_template`, `generate_pdf`). The agent's
instruction (system prompt) forces the call order so the model orchestrates
the pipeline rather than generating letter text itself. The FastAPI handler
calls `run_letter_agent(...)` synchronously, which spins up an ADK `Runner`
with an `InMemorySessionService` for the duration of a single request.

The XML parser, Word filler, and PDF converter are kept in `app/services/` as
deterministic functions; the agent never paraphrases member data.

## Environment variables

| Variable                  | Default            | Purpose                                       |
| ------------------------- | ------------------ | --------------------------------------------- |
| `GOOGLE_API_KEY`          | —                  | Required for Gemini via Google ADK            |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE`          | Set `TRUE` to route through Vertex AI         |
| `LETTER_AGENT_MODEL`      | `gemini-2.0-flash` | Model id used by the agent                    |
| `API_HOST` / `API_PORT`   | `0.0.0.0` / `8000` | Uvicorn bind                                  |
| `OUTPUT_DIR`              | `output`           | Where generated PDFs are written              |
