"""
PgVector factory for the Knowledge base.

Encapsulates embedder selection, search type, and table configuration.
"""

from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType

from config import AGENT_DB_URL


def build_vector_db() -> PgVector:
    """Create a PgVector instance configured for dbt knowledge."""
    return PgVector(
        db_url=AGENT_DB_URL,
        table_name="dbt_knowledge",
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    )
