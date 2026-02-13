"""
FastAPI application factory.

Creates and configures the FastAPI app with CORS middleware and custom routes.
Decoupled from AgentOS wiring so the app can be tested independently.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from config import CORS_ORIGINS


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application."""
    app = FastAPI(title="DBT Debug Agent")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    @app.get("/health")
    async def health():
        """Health check endpoint."""
        return {"status": "ok"}

    return app
