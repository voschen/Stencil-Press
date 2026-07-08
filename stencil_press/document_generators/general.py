import json
from typing import Any

from stencil_press.blueprint_edit_agent import call_text_model, parse_json_slice

from .base import GenerationContext


GENERAL_BLOCK_TREE_INSTRUCTIONS = """
You create compact PDF document layouts for Stencil Press.

Return only JSON in this shape:
{
  "children": [
    {
      "block_type": "Page",
      "bbox": [0, 0, 595, 842],
      "children": [
        {"block_type": "Title", "bbox": [72, 72, 523, 112], "html": "<b>Document title</b>"},
        {"block_type": "Text", "bbox": [72, 132, 523, 180], "html": "Paragraph text"}
      ]
    }
  ]
}

Rules:
- Use A4 dimensions: 595 by 842 points.
- Keep content inside x=72..523.
- Use Title, SectionHeader, Text, and Table block_type values.
- Use simple HTML only: <b>, <br>, <table>, <tr>, <th>, <td>.
- Create more pages if needed, but keep each page readable.
- Do not include markdown fences or explanation.
"""


class GeneralDocumentGenerator:
    mode = "general"

    def draft_block_tree(self, context: GenerationContext) -> dict[str, Any]:
        raw = call_text_model(
            label="draft_general_document",
            temperature=0.2,
            messages=[
                {"role": "system", "content": GENERAL_BLOCK_TREE_INSTRUCTIONS},
                {"role": "user", "content": self._compose_prompt(context)},
            ],
            response_format={"type": "json_object"},
        )
        return parse_json_slice(raw)

    @staticmethod
    def _compose_prompt(context: GenerationContext) -> str:
        return f"""Create a PDF document for this brief:

{context.prompt[:12000]}

Structured data, if any:
{json.dumps(context.data, ensure_ascii=False, indent=2)}

Options:
{json.dumps(context.options, ensure_ascii=False, indent=2)}
"""
