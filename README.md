# dbt Debug Agent

AI-powered multi-agent application that ingests dbt build logs, categorizes errors, and provides interactive debugging through a team of specialized agents — backed by RAG knowledge bases, GitHub integration, and Snowflake connectivity.

## Overview

dbt Debug Agent helps data engineers quickly triage and resolve dbt test failures by:

1. **Uploading** dbt build logs (JSON) and parsing test results automatically
2. **Categorizing** errors by type (schema, data, generic), data layer (raw, staging, marts), and domain
3. **Visualizing** error breakdowns with interactive charts and filterable tables
4. **Debugging** interactively through an AI assistant that coordinates three specialized agents

## Architecture

```
┌──────────────────┐       ┌──────────────────────────────────────────────┐
│                  │       │  Backend (AgentOS / FastAPI)  :7777          │
│  Next.js 15 UI   │──────▶│                                              │
│  :3000           │  SSE  │  ┌─────────────────────────────────────────┐ │
│                  │◀──────│  │  dbt-team (Supervisor)                  │ │
│  - Upload logs   │       │  │  ├── dbt-agent    → PostgreSQL queries  │ │
│  - View reports  │       │  │  ├── github-agent → Fetch model source  │ │
│  - Chat assistant│       │  │  └── snowflake-agent → Run diagnostics  │ │
└──────────────────┘       │  └─────────────────────────────────────────┘ │
                           │                                              │
                           │  Knowledge Bases (pgvector RAG)              │
                           │  REST API (upload, runs, errors, sessions)   │
                           └──────────┬──────────┬──────────┬────────────┘
                                      │          │          │
                              ┌───────▼──┐ ┌────▼────┐ ┌───▼──────┐
                              │PostgreSQL │ │ GitHub  │ │Snowflake │
                              │ + pgvector│ │   API   │ │Warehouse │
                              └──────────┘ └─────────┘ └──────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15, React 19, TypeScript, Tailwind CSS, Radix UI, Recharts, Framer Motion |
| **Backend** | Python, Agno framework, AgentOS, FastAPI, SQLAlchemy, Alembic |
| **LLM** | Claude Sonnet 4.5 (AWS Bedrock) |
| **Embeddings** | OpenAI `text-embedding-3-small` |
| **Database** | PostgreSQL 16 + pgvector |
| **Observability** | LangWatch |
| **Integrations** | GitHub API (PyGithub), Snowflake (key-pair / password auth) |

## Agents

The backend runs a **supervisor team** that delegates tasks to three specialized agents:

### dbt-agent
Queries the PostgreSQL database for test failures, error breakdowns, and run metadata. Uses RAG knowledge about dbt concepts, test patterns, root cause analysis, and medallion architecture.

### github-agent
Fetches dbt model source code, schema YAML files, macros, and dependency trees from your GitHub repository. Useful for inspecting the SQL behind a failing model.

### snowflake-agent
Runs read-only diagnostic queries against your Snowflake Analytics warehouse. Can list schemas, describe tables, and execute SELECT queries to validate data assumptions.

## Project Structure

```
dbt-errors-assistant/
├── backend/
│   ├── main.py                 # Entry point — wires agents and starts server
│   ├── config.py               # Environment and settings
│   ├── agents/                 # Agent definitions
│   │   ├── dbt_team.py         # Supervisor team
│   │   ├── dbt_agent/          # dbt-agent (SQL + RAG)
│   │   ├── github_agent/       # github-agent (code fetching)
│   │   └── snowflake_agent/    # snowflake-agent (warehouse queries)
│   ├── knowledge/              # RAG knowledge bases
│   │   ├── docs/               # dbt knowledge (concepts, patterns, workflows)
│   │   └── snowflake_tool/     # Snowflake knowledge (schema catalog, queries)
│   ├── api/                    # FastAPI REST endpoints
│   ├── db/                     # SQLAlchemy models + Alembic migrations
│   ├── services/               # Log parser, DB service, session service
│   ├── observability/          # LangWatch instrumentation
│   └── tests/                  # pytest test suite
├── frontend/
│   ├── src/app/                # Next.js App Router pages
│   │   ├── page.tsx            # Home — upload form + runs list
│   │   └── report/[id]/        # Report detail + AI assistant chat
│   ├── src/components/         # UI components (charts, tables, chat)
│   └── src/lib/                # API client, SSE parser, utilities
├── spec/                       # Project specification
├── docker-compose.yml          # PostgreSQL with pgvector
└── Makefile                    # Development commands
```

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker (for PostgreSQL)
- AWS credentials (for Claude via Bedrock)
- OpenAI API key (for embeddings)

### 1. Clone and Setup

```bash
git clone https://github.com/luismoriguerra/dbt-errors-assistant.git
cd dbt-errors-assistant
make setup
```

This starts PostgreSQL, installs all dependencies (backend + frontend), and runs database migrations.

### 2. Configure Environment

Copy the example and fill in your credentials:

```bash
cp backend/.env.example backend/.env
```

Required variables:

```env
# AWS Bedrock (LLM)
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_DEFAULT_REGION=us-east-2
AGENT_MODEL=us.anthropic.claude-sonnet-4-5-20250929-v1:0

# OpenAI (embeddings for RAG)
OPENAI_API_KEY=sk-your-openai-key

# Database (defaults match docker-compose)
DB_HOST=localhost
DB_PORT=5432
DB_USER=ai
DB_PASS=ai
DB_DATABASE=ai

# GitHub (for fetching dbt model source code)
GITHUB_TOKEN=ghp_your-github-token
GITHUB_REPO=org/repo-name
GITHUB_DEFAULT_BRANCH=main

# Snowflake (for diagnostic queries)
SNOWFLAKE_ACCOUNT=your-account.region.aws
DBT_ENV_SECRET_USER=your-snowflake-user
DBT_ENV_SECRET_PASS=your-snowflake-password
DBT_ENV_DATABASE=ANALYTICS_DEV
DBT_DEFAULT_SCHEMA=your-schema
DBT_ENV_ROLE=your-role
DBT_ENV_WAREHOUSE=your-warehouse
```

Optional variables:

```env
LANGWATCH_API_KEY=your-langwatch-key    # Observability
PRIVATE_KEY_PATH=/path/to/rsa_key.p8   # Snowflake key-pair auth
CORS_ORIGINS=http://localhost:3000      # Comma-separated origins
```

### 3. Run the Application

Start both servers in separate terminals:

```bash
# Terminal 1 — Backend (http://localhost:7777)
make backend

# Terminal 2 — Frontend (http://localhost:3000)
make frontend
```

Open [http://localhost:3000](http://localhost:3000) to use the application.

## API Endpoints

### Custom REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload-logs` | Upload a dbt log file (.log, .txt, .json) |
| `GET` | `/api/runs` | List all uploaded runs (paginated) |
| `GET` | `/api/runs/{run_id}` | Get run details with error breakdowns |
| `GET` | `/api/runs/{run_id}/errors` | Get errors with filtering (status, type, layer, domain) |
| `POST` | `/api/report-sessions` | Map an agent session to a report |
| `GET` | `/api/report-sessions/{report_id}` | List sessions for a report |
| `GET` | `/api/sessions/{session_id}/runs` | Get runs/messages for a session |
| `GET` | `/health` | Health check |

### AgentOS Endpoints (auto-generated)

| Endpoint | Description |
|----------|-------------|
| `/agents` | List available agents |
| `/teams` | List available teams |
| `/sessions` | Session management |

## Available Commands

| Command | Description |
|---------|-------------|
| `make setup` | First time setup (db + deps + migrations) |
| `make install` | Install all dependencies |
| `make install-backend` | Install backend Python dependencies |
| `make install-frontend` | Install frontend Node.js dependencies |
| `make db-up` | Start PostgreSQL container |
| `make db-down` | Stop PostgreSQL container |
| `make db-migrate` | Run database migrations |
| `make db-revision msg='...'` | Create a new Alembic migration |
| `make db-reset` | Reset database (drop + recreate + migrate) |
| `make backend` | Start backend server (port 7777) |
| `make frontend` | Start frontend server (port 3000) |
| `make dev` | Print instructions for running both servers |
| `make dev-tmux` | Start both servers in a tmux session |
| `make logs` | Show database container logs |
| `make check` | Run linters and syntax checks |
| `make clean` | Remove generated files and caches |

## Database Schema

| Table | Description |
|-------|-------------|
| `dbt_runs` | One row per uploaded dbt build execution |
| `dbt_test_results` | Individual test results with classification metadata |
| `dbt_error_details` | Extended error info (compiled SQL, error messages) |
| `session_report_map` | Maps AgentOS chat sessions to dbt run reports |
| `dbt_knowledge` | Vector embeddings for dbt RAG knowledge base |
| `snowflake_knowledge` | Vector embeddings for Snowflake RAG knowledge base |

## Testing

```bash
cd backend
pytest
```

Test coverage includes log parsing, API routes, database operations, GitHub tools, Snowflake tools, agent delegation routing, knowledge base loading, and test classification.

## License

MIT
