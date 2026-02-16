"""
Shared knowledge-base construction logic.

Both dbt and Snowflake knowledge builders delegate to this module so that
the insert / recreate pattern lives in one place.
"""

from pathlib import Path

from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType

from config import AGENT_DB_URL


def build_knowledge_from_docs(
    table_name: str,
    docs_dir: Path,
    recreate: bool = False,
) -> Knowledge:
    """Build a PgVector-backed Knowledge base from a directory of markdown docs.

    Args:
        table_name: PgVector table name (e.g. ``"dbt_knowledge"``).
        docs_dir: Path to the directory containing ``.md`` files to embed.
        recreate: If True, clears existing embeddings and re-inserts all files.
    """
    vector_db = PgVector(
        db_url=AGENT_DB_URL,
        table_name=table_name,
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    )

    if recreate:
        vector_db.delete()

    knowledge = Knowledge(vector_db=vector_db)
    knowledge.insert(path=str(docs_dir), skip_if_exists=not recreate)

    return knowledge
