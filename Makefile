.PHONY: help install install-backend install-frontend db-up db-down db-migrate db-revision backend frontend dev clean logs rebuild-knowledge

# Default target
help:
	@echo "DBT Debug Agent - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install          Install all dependencies (backend + frontend)"
	@echo "  make install-backend  Install backend Python dependencies"
	@echo "  make install-frontend Install frontend Node.js dependencies"
	@echo ""
	@echo "Database:"
	@echo "  make db-up            Start PostgreSQL container"
	@echo "  make db-down          Stop PostgreSQL container"
	@echo "  make db-migrate       Run database migrations"
	@echo "  make db-revision      Create new migration (usage: make db-revision msg='migration message')"
	@echo "  make db-reset         Reset database (drop and recreate)"
	@echo ""
	@echo "Development:"
	@echo "  make backend          Start backend server (port 7777)"
	@echo "  make frontend         Start frontend server (port 3000)"
	@echo "  make dev              Start both backend and frontend (requires tmux or run in separate terminals)"
	@echo ""
	@echo "Utilities:"
	@echo "  make logs             Show database container logs"
	@echo "  make clean            Remove generated files and caches"
	@echo "  make check            Run linters and type checks"
	@echo ""
	@echo "Knowledge:"
	@echo "  make rebuild-knowledge         Rebuild all knowledge bases (after updating docs)"
	@echo "  make rebuild-knowledge-dbt     Rebuild only dbt knowledge base"
	@echo "  make rebuild-knowledge-sf      Rebuild only Snowflake knowledge base"

# =============================================================================
# Installation
# =============================================================================

install: install-backend install-frontend
	@echo "All dependencies installed!"

install-backend:
	@echo "Installing backend dependencies..."
	cd backend && pip install -e .

install-frontend:
	@echo "Installing frontend dependencies..."
	cd frontend && npm install

# =============================================================================
# Database
# =============================================================================

db-up:
	@echo "Starting PostgreSQL..."
	docker compose up -d
	@echo "Waiting for database to be ready..."
	@sleep 3
	@echo "PostgreSQL is running on localhost:5432"

db-down:
	@echo "Stopping PostgreSQL..."
	docker compose down

db-migrate:
	@echo "Running database migrations..."
	cd backend && alembic upgrade head

db-revision:
	@echo "Creating new migration..."
	cd backend && alembic revision --autogenerate -m "$(msg)"

db-reset:
	@echo "Resetting database..."
	docker compose down -v
	docker compose up -d
	@sleep 3
	cd backend && alembic upgrade head
	@echo "Database reset complete!"

# =============================================================================
# Development Servers
# =============================================================================

backend:
	@echo "Starting backend server on http://localhost:7777..."
	cd backend && python main.py

frontend:
	@echo "Starting frontend server on http://localhost:3000..."
	cd frontend && npm run dev

# Start both servers (prints instructions)
dev:
	@echo "To run the full stack, open two terminal windows:"
	@echo ""
	@echo "  Terminal 1: make backend"
	@echo "  Terminal 2: make frontend"
	@echo ""
	@echo "Or if you have tmux installed, run: make dev-tmux"

# Start both servers using tmux
dev-tmux:
	@command -v tmux >/dev/null 2>&1 || { echo "tmux is not installed. Please install it or run 'make backend' and 'make frontend' in separate terminals."; exit 1; }
	tmux new-session -d -s dbt-debug 'make backend'
	tmux split-window -h 'make frontend'
	tmux attach-session -t dbt-debug

# =============================================================================
# Utilities
# =============================================================================

logs:
	docker compose logs -f

clean:
	@echo "Cleaning up..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".next" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "Cleanup complete!"

check:
	@echo "Running backend checks..."
	cd backend && python -m py_compile main.py api/routes.py services/log_parser.py services/db_service.py
	@echo "Backend syntax OK"
	@echo ""
	@echo "Running frontend checks..."
	cd frontend && npm run lint 2>/dev/null || echo "Lint not configured or has warnings"

# =============================================================================
# Knowledge Base Management
# =============================================================================

rebuild-knowledge:
	@echo "Rebuilding all knowledge bases..."
	cd backend && python rebuild_knowledge.py
	@echo "Done! Restart the backend to use the updated knowledge."

rebuild-knowledge-dbt:
	@echo "Rebuilding dbt knowledge base..."
	cd backend && python rebuild_knowledge.py --dbt
	@echo "Done! Restart the backend to use the updated knowledge."

rebuild-knowledge-sf:
	@echo "Rebuilding Snowflake knowledge base..."
	cd backend && python rebuild_knowledge.py --snowflake
	@echo "Done! Restart the backend to use the updated knowledge."

# =============================================================================
# Quick Start (first time setup)
# =============================================================================

setup: db-up install db-migrate
	@echo ""
	@echo "=========================================="
	@echo "Setup complete! To start developing:"
	@echo ""
	@echo "  Terminal 1: make backend"
	@echo "  Terminal 2: make frontend"
	@echo ""
	@echo "Then open http://localhost:3000"
	@echo "=========================================="
