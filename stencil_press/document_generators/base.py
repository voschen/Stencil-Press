from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class GenerationContext:
    prompt: str
    data: dict[str, Any] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)


class DocumentGenerator(Protocol):
    mode: str

    def draft_block_tree(self, context: GenerationContext) -> dict[str, Any]:
        """Draft Stencil block-tree JSON for this document mode."""
        ...
