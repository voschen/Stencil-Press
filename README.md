# Stencil Press

Stencil, but for documents.

Observe a PDF once. Extract the layout pattern. Rebuild new documents that keep the same visual language without manually recreating the template every time.

## What It Does

Stencil Press turns a source PDF into a reusable document structure:

- extracts layout, typography, spacing, images, boxes, and tables
- builds an intermediate document blueprint
- generates a PDF from a natural-language brief
- generates a PDF by filling a selected or uploaded template
- revises a PDF from a natural-language brief
- rebuilds an uploaded PDF through the layout engine
- renders native PDF-blueprint JSON and supported external JSON shapes directly into a PDF

The goal is simple: stop rebuilding the same document patterns by hand.

## Status

Early working prototype. The architecture is being cleaned up while the extraction and rendering loop gets sharper.

## Stack

Python, FastAPI, Pydantic, PyMuPDF, pdfplumber, ReportLab, OpenAI-compatible API

Frontend is a single-file React UI loaded from `frontend/index.html`.

## Install

```powershell
python -m pip install -r requirements.txt
```

If dependency installation hangs on Windows, install the heavier PDF packages one at a time:

```powershell
python -m pip install pymupdf reportlab pdfplumber
python -m pip install arabic-reshaper python-bidi
```

## Environment

Create a local `.env` file. It is ignored by Git.

```env
STENCIL_PRESS_OPENROUTER_KEY=your_key_here
STENCIL_PRESS_MODEL=deepseek/deepseek-v4-flash
STENCIL_PRESS_LOG_LEVEL=DEBUG
```

`OPEN_ROUTER_API_KEY` is also supported as a fallback.

Set `STENCIL_PRESS_LOG_LEVEL` to `DEBUG`, `INFO`, `WARNING`, or `ERROR`. Logs are
printed to the terminal running the API; production platforms should collect that
standard output rather than writing application logs to a local text file.

## Run

```powershell
uvicorn stencil_press.api.app:app --reload
```

Then open:

```text
frontend/index.html
```

## API

### `POST /pdf/generate`

Generate a new PDF from a selected document mode. Returns a PDF. `data` contains
the document facts/content; `options` contains layout and formatting preferences.

```json
{
  "mode": "general",
  "prompt": "Create a one-page event flyer for...",
  "data": {},
  "options": {},
  "output_pdf": "test_results/generated_document.pdf"
}
```

Supported modes:

- `general`: generic prompt-to-document generation
- `cv`: CV/resume generation with CV-specific layout instructions

### `POST /pdf/from-template`

Upload a base64 template PDF and a brief. Returns a generated PDF using the template layout.

```json
{
  "template_pdf": "base64_pdf_here",
  "user_brief": "Use this template for...",
  "output_pdf": "test_results/template_generated_document.pdf",
  "page_limit": 10
}
```

### `POST /pdf/edit`

Upload a base64 PDF and a brief. Returns a revised PDF.

```json
{
  "input_pdf": "base64_pdf_here",
  "user_brief": "rewrite this document with...",
  "output_pdf": "test_results/edited_document.pdf",
  "page_limit": 10
}
```

### `POST /pdf-to-json`

Convert a base64 PDF to native PDF-blueprint JSON and rebuild it for visual
comparison. Returns JSON containing `document_json`, `json_format`, and
`rebuilt_pdf_base64` (for a frontend preview of the rebuilt PDF).

```json
{
  "input_pdf": "base64_pdf_here",
  "output_pdf": "test_results/rebuilt_document.pdf",
  "page_limit": 10
}
```

### `POST /json-to-pdf`

Render JSON into a PDF. Supported formats:

- `pdf_blueprint`: the native page-list JSON produced by `pdf_blueprint_io.extract_pdf_blueprint`
- `docling`: Docling-style extraction JSON with `texts`, `groups`, `tables`, and `pages`
- `block_tree`: the simple page/block JSON used by prompt drafting
- `auto`: detects native PDF-blueprint JSON first, then block-tree JSON, then falls back to Docling

Legacy aliases are also accepted: `raw_blueprint`, `structured`, and `block`.

```json
{
  "document_json": [
    {
      "page_width": 595,
      "page_height": 842,
      "headers": [],
      "body": [],
      "footers": []
    }
  ],
  "output_pdf": "test_results/json_render.pdf",
  "json_format": "pdf_blueprint"
}
```

## Architecture

Stencil Press uses one canonical editable model: the document blueprint. Everything either creates it, adapts into it, edits it, or renders it.

```text
Existing PDF
  -> pdf_blueprint_io.extract_pdf_blueprint
  -> native PDF-blueprint JSON
  -> blueprint_model.build_document_blueprint
  -> editable DocumentBlueprint

Prompt only
  -> blueprint_draft_agent
  -> document_generators.<mode>
  -> block-tree JSON
  -> blueprint_adapters.BlockTreeBlueprintAdapter
  -> editable DocumentBlueprint

External extraction JSON
  -> blueprint_adapters.DoclingBlueprintAdapter
  -> editable DocumentBlueprint

Editable DocumentBlueprint
  -> blueprint_edit_agent applies LLM edit commands
  -> blueprint_model.export_render_pages
  -> native PDF-blueprint JSON
  -> pdf_blueprint_io.render_pdf_blueprint
  -> final PDF
```

`blueprint_workflows.py` is intentionally thin: it chooses which path to run for each API route and delegates the real work to the I/O, adapter, model, draft-agent, or edit-agent modules.

## Project Layout

```text
stencil_press/
  api/
    app.py
    schemas.py
  document_generators/
    general.py              # Generic prompt -> block tree
    cv.py                   # CV/resume prompt/data -> block tree
  blueprint_adapters.py      # External JSON shapes -> editable blueprint
  blueprint_draft_agent.py   # Mode registry + dispatch for document generators
  blueprint_edit_agent.py    # LLM planning/writing/editing over blueprints
  blueprint_model.py         # Editable blocks, gaps, pages, commands, layout
  blueprint_workflows.py     # API-facing orchestration
  core.py
  pdf_blueprint_io.py        # PDF extraction and final PDF rendering
frontend/
  index.html
```

## Notes

This repo does not commit secrets, generated PDFs, or local environment files. Keep `.env` local.
