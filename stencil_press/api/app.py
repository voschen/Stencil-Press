import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from stencil_press.api.schemas import (
    GeneratePdfRequest,
    JsonRenderRequest,
    PdfEditRequest,
    PdfRebuildRequest,
    PromptPdfRequest,
    TemplatePdfRequest,
)
from stencil_press.blueprint_workflows import (
    edit_pdf_from_prompt,
    generate_pdf,
    generate_pdf_from_prompt,
    generate_pdf_from_template,
    rebuild_pdf,
    render_pdf_from_json,
)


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


@app.post("/rebuild")
def rebuild_document(req: PdfRebuildRequest):
    try:
        path = rebuild_pdf(req.input_pdf, req.output_pdf, req.page_limit)
        return pdf_response(path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/pdf/rebuild")
def rebuild_pdf_document(req: PdfRebuildRequest):
    return rebuild_document(req)


@app.post("/render-structured")
def render_structured_document(req: JsonRenderRequest):
    return render_json_document(req)


@app.post("/pdf/from-json")
def render_json_document(req: JsonRenderRequest):
    try:
        path = render_pdf_from_json(req.document_json, req.output_pdf, req.json_format)
        return pdf_response(path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/revise")
def revise_document(req: PdfEditRequest):
    return edit_pdf_document(req)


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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/pdf/from-prompt")
def generate_prompt_pdf_document(req: PromptPdfRequest):
    try:
        path = generate_pdf_from_prompt(
            user_brief=req.user_brief,
            output_pdf=req.output_pdf,
            template_pdf=req.template_pdf,
            page_limit=req.page_limit,
        )
        return pdf_response(path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/")
def root():
    return {
        "message": "Stencil Press API is running",
        "routes": [
            "/pdf/generate",
            "/pdf/from-template",
            "/pdf/edit",
            "/pdf/rebuild",
            "/pdf/from-json",
        ],
    }
