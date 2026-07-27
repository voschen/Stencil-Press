import logging
import os
from base64 import b64encode

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from stencil_press.api.schemas import (
    GeneratePdfRequest,
    JsonRenderRequest,
    PdfEditRequest,
    PdfRebuildRequest,
    TemplatePdfRequest,
)
from stencil_press.blueprint_workflows import (
    edit_pdf_from_prompt,
    generate_pdf,
    generate_pdf_from_template,
    rebuild_pdf_to_json,
    render_pdf_from_json,
)


load_dotenv()

LOG_LEVEL = os.getenv("STENCIL_PRESS_LOG_LEVEL", "INFO").upper()
if LOG_LEVEL not in logging.getLevelNamesMapping():
    LOG_LEVEL = "INFO"

logger = logging.getLogger("stencil_press.api")
logger.setLevel(LOG_LEVEL)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s",
        )
    )
    logger.addHandler(handler)
logger.propagate = False


app = FastAPI(title="Stencil Press API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def pdf_response(path: str) -> FileResponse:
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=os.path.basename(path),
    )


def internal_server_error(operation: str) -> HTTPException:
    """Log the active exception privately and return a safe API response."""
    logger.exception("%s failed", operation)
    return HTTPException(
        status_code=500,
        detail="An internal server error occurred. Check the server logs for details.",
    )


@app.post("/pdf-to-json")
def convert_pdf_to_json(req: PdfRebuildRequest):
    """Convert a PDF to native blueprint JSON and include a rebuilt PDF preview."""
    try:
        path, document_json = rebuild_pdf_to_json(
            req.input_pdf,
            req.output_pdf,
            req.page_limit,
        )
        with open(path, "rb") as rebuilt_pdf:
            rebuilt_pdf_base64 = b64encode(rebuilt_pdf.read()).decode("ascii")
        return JSONResponse(
            content={
                "document_json": document_json,
                "json_format": "pdf_blueprint",
                "rebuilt_pdf_base64": rebuilt_pdf_base64,
            },
        )
    except Exception:
        raise internal_server_error("PDF to JSON conversion")


@app.post("/json-to-pdf")
def convert_json_to_pdf(req: JsonRenderRequest):
    try:
        path = render_pdf_from_json(req.document_json, req.output_pdf, req.json_format)
        return pdf_response(path)
    except Exception:
        raise internal_server_error("structured PDF render")


@app.post("/pdf/edit")
def edit_pdf_document(req: PdfEditRequest):
    try:
        path = edit_pdf_from_prompt(
            input_pdf=req.input_pdf,
            user_brief=req.user_brief,
            output_pdf=req.output_pdf,
            page_limit=req.page_limit,
        )
        return pdf_response(path)
    except Exception:
        raise internal_server_error("PDF edit")


@app.post("/pdf/from-template")
def generate_template_pdf_document(req: TemplatePdfRequest):
    try:
        path = generate_pdf_from_template(
            user_brief=req.user_brief,
            output_pdf=req.output_pdf,
            template_pdf=req.template_pdf,
            page_limit=req.page_limit,
        )
        return pdf_response(path)
    except Exception:
        raise internal_server_error("template PDF generation")


@app.post("/pdf/generate")
def generate_pdf_document(req: GeneratePdfRequest):
    try:
        path = generate_pdf(
            mode=req.mode,
            prompt=req.prompt,
            data=req.data,
            options=req.options,
            output_pdf=req.output_pdf,
        )
        return pdf_response(path)
    except Exception:
        raise internal_server_error("PDF generation")


@app.get("/")
def root():
    return {
        "message": "Stencil Press API is running",
        "routes": [
            "/pdf/generate",
            "/pdf/from-template",
            "/pdf/edit",
            "/pdf-to-json",
            "/json-to-pdf",
        ],
    }
