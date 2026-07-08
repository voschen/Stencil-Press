import json
import os
from typing import Any, Literal

from .blueprint_draft_agent import draft_block_tree
from .blueprint_model import rebuild_pdf_from_base64
from .blueprint_edit_agent import revise_pdf_from_brief
from .blueprint_adapters import render_block_tree_json_pdf, render_docling_json_pdf
from .pdf_blueprint_io import render_pdf_blueprint


JsonRenderFormat = Literal[
    "auto",
    "pdf_blueprint",
    "raw_blueprint",
    "docling",
    "structured",
    "block_tree",
    "block",
]


def _ensure_output_parent(output_pdf: str) -> None:
    parent = os.path.dirname(output_pdf)
    if parent:
        os.makedirs(parent, exist_ok=True)


def _is_block_tree(document_json: dict[str, Any]) -> bool:
    if not isinstance(document_json, dict):
        return False
    children = document_json.get("children")
    if not isinstance(children, list):
        return False
    return any(child.get("block_type") == "Page" for child in children if isinstance(child, dict))


def _is_pdf_blueprint_page(page: Any) -> bool:
    return (
        isinstance(page, dict)
        and "page_width" in page
        and "page_height" in page
        and "body" in page
        and isinstance(page.get("body"), list)
    )


def _is_pdf_blueprint_json(document_json: Any) -> bool:
    if isinstance(document_json, list):
        return all(_is_pdf_blueprint_page(page) for page in document_json)
    if isinstance(document_json, dict):
        pages = document_json.get("pages")
        return isinstance(pages, list) and all(_is_pdf_blueprint_page(page) for page in pages)
    return False


def _as_pdf_blueprint_pages(document_json: Any) -> list[dict[str, Any]]:
    if isinstance(document_json, list):
        return document_json
    if isinstance(document_json, dict) and isinstance(document_json.get("pages"), list):
        return document_json["pages"]
    raise ValueError("Expected native PDF blueprint JSON as a page list or {'pages': [...]}")


def render_pdf_from_json(
    document_json: Any,
    output_pdf: str = "test_results/json_render.pdf",
    json_format: JsonRenderFormat = "auto",
) -> str:
    """Render native PDF-blueprint JSON, Docling JSON, or Stencil block-tree JSON."""
    _ensure_output_parent(output_pdf)

    if json_format in ("pdf_blueprint", "raw_blueprint") or (
        json_format == "auto" and _is_pdf_blueprint_json(document_json)
    ):
        pages = _as_pdf_blueprint_pages(document_json)
        render_pdf_blueprint(json.dumps(pages), output_pdf)
        return output_pdf

    if json_format in ("block_tree", "block") or (
        json_format == "auto" and _is_block_tree(document_json)
    ):
        return render_block_tree_json_pdf(document_json, output_pdf)

    if json_format in ("docling", "structured", "auto"):
        return render_docling_json_pdf(document_json, output_pdf)

    raise ValueError(f"Unsupported json_format: {json_format}")


def rebuild_pdf(
    input_pdf: str,
    output_pdf: str = "test_results/rebuilt_document.pdf",
    page_limit: int = 10,
) -> str:
    _ensure_output_parent(output_pdf)
    rebuild_pdf_from_base64(input_pdf, output_pdf, page_limit=page_limit)
    return output_pdf


def edit_pdf_from_prompt(
    input_pdf: str,
    user_brief: str,
    output_pdf: str = "test_results/edited_document.pdf",
    page_limit: int = 10,
) -> str:
    _ensure_output_parent(output_pdf)
    revise_pdf_from_brief(
        pdf_b64=input_pdf,
        user_request=user_brief,
        output_pdf=output_pdf,
        page_limit=page_limit,
    )
    return output_pdf


def _resolve_template_pdf_base64(
    template_pdf: str | None = None,
) -> str:
    if template_pdf:
        return template_pdf

    raise ValueError("Provide template_pdf")


def generate_pdf_from_template(
    user_brief: str,
    output_pdf: str = "test_results/template_generated_document.pdf",
    template_pdf: str | None = None,
    page_limit: int = 10,
) -> str:
    _ensure_output_parent(output_pdf)
    template_b64 = _resolve_template_pdf_base64(template_pdf=template_pdf)
    return edit_pdf_from_prompt(template_b64, user_brief, output_pdf, page_limit)


def generate_pdf_from_prompt(
    user_brief: str,
    output_pdf: str = "test_results/generated_document.pdf",
    template_pdf: str | None = None,
    page_limit: int = 10,
) -> str:
    if template_pdf:
        return generate_pdf_from_template(
            user_brief=user_brief,
            output_pdf=output_pdf,
            template_pdf=template_pdf,
            page_limit=page_limit,
        )

    document_json = draft_block_tree(mode="general", prompt=user_brief)
    return render_pdf_from_json(document_json, output_pdf, json_format="block_tree")


def generate_pdf(
    mode: str,
    prompt: str,
    output_pdf: str = "test_results/generated_document.pdf",
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> str:
    _ensure_output_parent(output_pdf)
    document_json = draft_block_tree(
        mode=mode,
        prompt=prompt,
        data=data,
        options=options,
    )
    return render_pdf_from_json(document_json, output_pdf, json_format="block_tree")
