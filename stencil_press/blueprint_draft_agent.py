from typing import Any

from .document_generators import (
    CvDocumentGenerator,
    DocumentGenerator,
    GeneralDocumentGenerator,
    GenerationContext,
)


GENERATOR_REGISTRY: dict[str, DocumentGenerator] = {
    GeneralDocumentGenerator.mode: GeneralDocumentGenerator(),
    CvDocumentGenerator.mode: CvDocumentGenerator(),
}


def available_generation_modes() -> list[str]:
    return sorted(GENERATOR_REGISTRY)


def draft_block_tree(
    mode: str,
    prompt: str,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized_mode = (mode or "general").strip().lower()
    generator = GENERATOR_REGISTRY.get(normalized_mode)
    if generator is None:
        supported = ", ".join(available_generation_modes())
        raise ValueError(f"Unsupported generation mode '{mode}'. Supported modes: {supported}")

    context = GenerationContext(
        prompt=prompt,
        data=data or {},
        options=options or {},
    )
    return generator.draft_block_tree(context)


def draft_block_tree_from_prompt(user_brief: str) -> dict[str, Any]:
    return draft_block_tree(mode="general", prompt=user_brief)
