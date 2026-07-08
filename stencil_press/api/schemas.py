from typing import Any, Literal

from pydantic import BaseModel, Field


class JsonRenderRequest(BaseModel):
    document_json: Any
    output_pdf: str = "test_results/json_render.pdf"
    json_format: Literal[
        "auto",
        "pdf_blueprint",
        "raw_blueprint",
        "docling",
        "structured",
        "block_tree",
        "block",
    ] = "auto"


class PdfRebuildRequest(BaseModel):
    input_pdf: str
    output_pdf: str = "test_results/rebuilt_document.pdf"
    page_limit: int = 10


class PdfEditRequest(BaseModel):
    input_pdf: str
    user_brief: str
    output_pdf: str = "test_results/edited_document.pdf"
    page_limit: int = 10


class GeneratePdfRequest(BaseModel):
    mode: Literal["general", "cv"] = "general"
    prompt: str
    data: dict[str, Any] = Field(default_factory=dict)
    options: dict[str, Any] = Field(default_factory=dict)
    output_pdf: str = "test_results/generated_document.pdf"


class PromptPdfRequest(BaseModel):
    user_brief: str
    output_pdf: str = "test_results/generated_document.pdf"
    template_pdf: str | None = None
    page_limit: int = 10


class TemplatePdfRequest(BaseModel):
    user_brief: str
    output_pdf: str = "test_results/template_generated_document.pdf"
    template_pdf: str | None = None
    page_limit: int = 10
