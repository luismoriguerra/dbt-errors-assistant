"""
Agno Knowledge / RAG setup.

Provides a factory to build and populate the Knowledge base from markdown docs.
"""

from pathlib import Path

from agno.knowledge.knowledge import Knowledge

from knowledge._base import build_knowledge_from_docs

# Path to the markdown knowledge documents
DOCS_DIR = Path(__file__).parent / "docs"


def build_knowledge(recreate: bool = False) -> Knowledge:
    """Build the dbt Knowledge base and load markdown documents."""
    return build_knowledge_from_docs(
        table_name="dbt_knowledge",
        docs_dir=DOCS_DIR,
        recreate=recreate,
    )


__all__ = ["build_knowledge"]
