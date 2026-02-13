"""
Snowflake Knowledge / RAG setup.

Provides a factory to build and populate the Snowflake-specific Knowledge base
from markdown docs in knowledge/snowflake_tool/docs/.

Uses a separate PgVector table ('snowflake_knowledge') so it does not collide
with the general dbt knowledge base.
"""

from pathlib import Path

from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType

from config import AGENT_DB_URL

# Path to the Snowflake-specific knowledge documents
SNOWFLAKE_DOCS_DIR = Path(__file__).parent / "snowflake_tool" / "docs"


def build_snowflake_knowledge() -> Knowledge:
    """Build the Snowflake Knowledge base and load markdown documents.

    Creates a PgVector-backed Knowledge instance with its own table
    ('snowflake_knowledge') and inserts all markdown files from
    knowledge/snowflake_tool/docs/ (skipping files already embedded).
    """
    vector_db = PgVector(
        db_url=AGENT_DB_URL,
        table_name="snowflake_knowledge",
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    )
    knowledge = Knowledge(vector_db=vector_db)

    # Load markdown files on startup (skips files already embedded)
    knowledge.insert(path=str(SNOWFLAKE_DOCS_DIR), skip_if_exists=True)

    return knowledge


__all__ = ["build_snowflake_knowledge"]
