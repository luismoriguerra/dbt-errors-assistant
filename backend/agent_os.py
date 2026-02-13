"""
Application entry point -- composes agent, FastAPI app, and AgentOS.
"""

import logging
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agno.agent import Agent
from agno.db.postgres import PostgresDb
from agno.knowledge.knowledge import Knowledge
from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.os import AgentOS
from agno.tools.sql import SQLTools
from agno.vectordb.pgvector import PgVector
from agno.vectordb.search import SearchType

import instrumentation
from api.routes import router
from config import AGENT_DB_URL, CORS_ORIGINS, LOG_LEVEL, MODEL
from instructions import AGENT_INSTRUCTIONS

# ---------------------------------------------------------------------------
# Logging configuration
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)-8s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Instrumentation (LangWatch + AgnoInstrumentor)
# ---------------------------------------------------------------------------
instrumentation.setup()

# ---------------------------------------------------------------------------
# Knowledge base (Agentic RAG from markdown files)
# ---------------------------------------------------------------------------
knowledge_dir = Path(__file__).parent / "knowledge"

vector_db = PgVector(
    db_url=AGENT_DB_URL,
    table_name="dbt_knowledge",
    search_type=SearchType.hybrid,
    embedder=OpenAIEmbedder(id="text-embedding-3-small"),
)

knowledge = Knowledge(vector_db=vector_db)

# Load markdown files on startup (skips files already embedded)
knowledge.insert(path=str(knowledge_dir), skip_if_exists=True)

# ---------------------------------------------------------------------------
# dbt-assistant Agent
# ---------------------------------------------------------------------------
agent_db = PostgresDb(db_url=AGENT_DB_URL)

dbt_assistant = Agent(
    name="dbt-assistant",
    model=MODEL,
    tools=[SQLTools(db_url=AGENT_DB_URL)],
    db=agent_db,
    knowledge=knowledge,
    search_knowledge=True,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    learning=True,
    instructions=AGENT_INSTRUCTIONS,
)

# ---------------------------------------------------------------------------
# FastAPI app + AgentOS (BYO FastAPI pattern)
# ---------------------------------------------------------------------------
fastapi_app = FastAPI(title="DBT Debug Agent")

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

fastapi_app.include_router(router)


@fastapi_app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}


# Integrate AgentOS into the existing FastAPI app
agent_os = AgentOS(agents=[dbt_assistant], base_app=fastapi_app)
app = agent_os.get_app()

logger.info("DBT Debug Agent ready (CORS origins: %s)", CORS_ORIGINS)


if __name__ == "__main__":
    uvicorn.run("agent_os:app", host="0.0.0.0", port=7777, reload=True)
