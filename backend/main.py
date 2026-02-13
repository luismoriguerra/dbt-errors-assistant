"""
Application entry point.

Thin composition root that wires observability, FastAPI app, and AgentOS together.
All logic lives in the packages it imports.
"""

import logging

import uvicorn
from agno.os import AgentOS
from fastapi.middleware.cors import CORSMiddleware

from agents import get_teams
from api.app import create_app
from config import CORS_ORIGINS, LOG_LEVEL
from observability import setup as setup_observability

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
setup_observability()

# ---------------------------------------------------------------------------
# FastAPI app + AgentOS
# ---------------------------------------------------------------------------
fastapi_app = create_app()
agent_os = AgentOS(teams=get_teams(), base_app=fastapi_app)
app = agent_os.get_app()

# AgentOS wraps the base app, so the CORS middleware on fastapi_app doesn't
# cover the outer app.  Add it to the final served app as well.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("DBT Debug Team ready (CORS origins: %s)", CORS_ORIGINS)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=7777, reload=True)
