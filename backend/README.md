# DBT Debug Agent - Backend

AgentOS-powered backend for parsing and analyzing dbt build logs.

## Setup

### 1. Start PostgreSQL

```bash
# From the project root
docker compose up -d
```

### 2. Install Dependencies

```bash
cd backend
pip install -e .
```

### 3. Run Database Migrations

```bash
cd backend
alembic revision --autogenerate -m "Initial tables"
alembic upgrade head
```

### 4. Start the Server

```bash
cd backend
python agent_os.py
```

The server will be available at `http://localhost:7777`.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/upload-logs` | POST | Upload a dbt log file for parsing |
| `/api/runs` | GET | List all uploaded runs |
| `/api/runs/{run_id}` | GET | Get run details with summaries |
| `/api/runs/{run_id}/errors` | GET | Get errors with filtering |

## Environment Variables

The backend uses the `.env` file in the project root:

- `DB_HOST` - PostgreSQL host (default: localhost)
- `DB_PORT` - PostgreSQL port (default: 5432)
- `DB_USER` - PostgreSQL user (default: ai)
- `DB_PASS` - PostgreSQL password (default: ai)
- `DB_DATABASE` - PostgreSQL database (default: ai)
