# DBT Debug Agent

AI-powered agent application that ingests dbt daily build logs, categorizes errors, and provides interactive debugging.

## Project Structure

```
dbt-errors-assistant/
├── backend/                 # AgentOS FastAPI backend
│   ├── main.py             # Thin entry point (wires & serves)
│   ├── config.py           # Environment & settings
│   ├── agents/             # Agno Agent definitions
│   ├── knowledge/          # RAG knowledge base & vector DB setup
│   │   └── docs/           # Markdown knowledge documents
│   ├── tools/              # Custom Agno tools
│   ├── instructions/       # Agent prompts & schema docs
│   ├── api/                # FastAPI REST endpoints
│   ├── db/                 # Database models and migrations
│   ├── services/           # Business logic
│   ├── observability/      # Instrumentation & monitoring
│   └── tests/              # Test suite
├── frontend/               # Next.js frontend
│   ├── src/app/           # Next.js App Router pages
│   ├── src/components/    # React components
│   └── src/lib/           # Utilities and API client
├── spec/                   # Project specification
└── docker-compose.yml     # PostgreSQL database
```

## Quick Start

### First Time Setup

```bash
make setup
```

This will start PostgreSQL, install all dependencies, and run database migrations.

### Running the Application

In two separate terminals:

```bash
# Terminal 1 - Backend (http://localhost:7777)
make backend

# Terminal 2 - Frontend (http://localhost:3000)
make frontend
```

Then open http://localhost:3000

## Available Commands

Run `make help` to see all available commands:

| Command | Description |
|---------|-------------|
| `make setup` | First time setup (db + deps + migrations) |
| `make install` | Install all dependencies |
| `make db-up` | Start PostgreSQL container |
| `make db-down` | Stop PostgreSQL container |
| `make db-migrate` | Run database migrations |
| `make db-revision msg='...'` | Create new migration |
| `make backend` | Start backend server (port 7777) |
| `make frontend` | Start frontend server (port 3000) |
| `make logs` | Show database container logs |
| `make clean` | Remove generated files and caches |

## Environment Variables

Create a `.env` file in the project root:

```env
# Database
DB_HOST=localhost
DB_PORT=5432
DB_USER=ai
DB_PASS=ai
DB_DATABASE=ai

# AI Models (for future agent features)
OPENAI_API_KEY=your-key
ANTHROPIC_API_KEY=your-key
```

## Features

### Phase 1 (Current)
- Upload dbt log files
- Parse and extract test results
- Classify errors by type, data layer, and domain
- View detailed reports with charts and filterable tables

### Future Phases
- AI-powered error analysis
- Chat interface for debugging
- Automated fix suggestions
- Trend analysis across runs
