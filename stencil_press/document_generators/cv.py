import json
from typing import Any

from stencil_press.blueprint_edit_agent import call_text_model, parse_json_slice

from .base import GenerationContext


CV_BLOCK_TREE_INSTRUCTIONS = """
You create CV and resume PDFs for Stencil Press.

Return only Stencil block-tree JSON:
{
  "children": [
    {
      "block_type": "Page",
      "bbox": [0, 0, 595, 842],
      "children": [
        {"block_type": "Title", "bbox": [72, 52, 523, 86], "html": "<b>Candidate Name</b>"},
        {"block_type": "Text", "bbox": [72, 92, 523, 116], "html": "email | phone | location | links"},
        {"block_type": "SectionHeader", "bbox": [72, 140, 523, 160], "html": "<b>Profile</b>"},
        {"block_type": "Text", "bbox": [72, 166, 523, 210], "html": "Short professional summary."}
      ]
    }
  ]
}

CV rules:
- Use A4 dimensions: 595 by 842 points.
- Keep readable margins. Default content range is x=72..523.
- Prefer one page unless options.page_count asks for multi_page or the content is clearly too long.
- For "us_resume", avoid photo and personal details unrelated to work eligibility.
- For "eu_cv" or "swiss_cv", personal details/photo may be included if present.
- For "academic_cv", allow multiple pages and include publications, awards, and research sections.
- Use these section names when relevant: Profile, Experience, Education, Skills, Languages, Projects, Certifications, Awards, Publications, References.
- Use SectionHeader blocks for section titles.
- Use Text blocks for role entries and bullets. Separate bullets with <br>.
- Use simple HTML only: <b>, <br>, <table>, <tr>, <th>, <td>.
- Do not invent credentials, employers, degrees, dates, languages, or metrics. If the prompt is vague, keep content generic and honest.
- Do not include markdown fences or explanation.
"""


class CvDocumentGenerator:
    mode = "cv"

    def draft_block_tree(self, context: GenerationContext) -> dict[str, Any]:
        raw = call_text_model(
            label="draft_cv_document",
            temperature=0.15,
            messages=[
                {"role": "system", "content": CV_BLOCK_TREE_INSTRUCTIONS},
                {"role": "user", "content": self._compose_prompt(context)},
            ],
            response_format={"type": "json_object"},
        )
        return parse_json_slice(raw)

    @staticmethod
    def _compose_prompt(context: GenerationContext) -> str:
        return f"""Create a CV/resume PDF from this request.

User request:
{context.prompt[:12000]}

Structured CV data, if supplied:
{json.dumps(context.data, ensure_ascii=False, indent=2)}

CV options:
{json.dumps(context.options, ensure_ascii=False, indent=2)}

Interpret common options:
- format: us_resume | eu_cv | swiss_cv | academic_cv
- layout: single_column | sidebar | compact
- page_count: one_page | multi_page
- photo: true | false
- locale: en | fr | de | it | es | other
"""
