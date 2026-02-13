"""
Agno Knowledge / RAG setup.

Provides a factory to build and populate the Knowledge base from markdown docs.
"""

from pathlib import Path

from agno.knowledge.knowledge import Knowledge

from knowledge.vector_db import build_vector_db

# Path to the markdown knowledge documents
DOCS_DIR = Path(__file__).parent / "docs"


def build_knowledge() -> Knowledge:
    """Build the Knowledge base and load markdown documents.

    Creates a PgVector-backed Knowledge instance and inserts all markdown
    files from the docs/ directory (skipping files already embedded).
    """
    vector_db = build_vector_db()
    knowledge = Knowledge(vector_db=vector_db)

    # Load markdown files on startup (skips files already embedded)
    knowledge.insert(path=str(DOCS_DIR), skip_if_exists=True)

    return knowledge


__all__ = ["build_knowledge"]
