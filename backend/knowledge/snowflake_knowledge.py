"""
Snowflake Knowledge / RAG setup.

Uses a separate PgVector table ('snowflake_knowledge') so it does not collide
with the general dbt knowledge base.
"""

from pathlib import Path

from agno.knowledge.knowledge import Knowledge

from knowledge._base import build_knowledge_from_docs

# Path to the Snowflake-specific knowledge documents
SNOWFLAKE_DOCS_DIR = Path(__file__).parent / "snowflake_tool" / "docs"


def build_snowflake_knowledge(recreate: bool = False) -> Knowledge:
    """Build the Snowflake Knowledge base and load markdown documents."""
    return build_knowledge_from_docs(
        table_name="snowflake_knowledge",
        docs_dir=SNOWFLAKE_DOCS_DIR,
        recreate=recreate,
    )


__all__ = ["build_snowflake_knowledge"]
