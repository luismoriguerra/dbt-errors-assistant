# Team Integration

How to register an agent as a member of an Agno Team (Supervisor pattern) and configure delegation routing.

## Architecture

```
AgentOS
  |
  v
dbt_team (Team, Supervisor)
  |-- model: Claude (shared by all members)
  |-- db: PostgresDb (shared session storage)
  |-- instructions: TEAM_INSTRUCTIONS (routing rules)
  |
  +-- dbt_agent        (queries PostgreSQL for dbt logs)
  +-- github_agent     (fetches files from GitHub)
  +-- snowflake_agent  (queries Snowflake warehouse)
```

The Team supervisor receives user messages, reads its delegation instructions, and routes tasks to the appropriate member agent. Members do NOT communicate directly with each other -- all coordination flows through the supervisor.

## File Layout

| File | Purpose |
|------|---------|
| `backend/agents/<agent_name>/` | Agent package (4 files) |
| `backend/agents/dbt_team.py` | Team definition with members list |
| `backend/agents/__init__.py` | Exports `get_teams()` for AgentOS |
| `backend/instructions/team.py` | Team-level delegation routing instructions |
| `backend/config.py` | Shared configuration (MODEL, DB URLs, API keys) |
| `backend/main.py` | AgentOS entry point |

## Step-by-Step Registration

### 1. Create the Agent Package

Follow the 4-file pattern documented in the main SKILL.md:

```
backend/agents/github_agent/
  __init__.py
  agent.py
  tools.py
  instructions.py
```

### 2. Import and Add to Team Members

In `backend/agents/dbt_team.py`:

```python
from agno.db.postgres import PostgresDb
from agno.team import Team

from agents.dbt_agent import dbt_agent
from agents.github_agent import github_agent      # import your agent
from agents.snowflake_agent import snowflake_agent
from config import AGENT_DB_URL, MODEL
from instructions.team import TEAM_INSTRUCTIONS

team_db = PostgresDb(db_url=AGENT_DB_URL)

dbt_team = Team(
    name="dbt-team",
    model=MODEL,
    members=[dbt_agent, github_agent, snowflake_agent],  # add to members list
    db=team_db,
    instructions=TEAM_INSTRUCTIONS,
    add_history_to_context=True,
    num_history_runs=10,
    markdown=True,
    show_members_responses=True,
)
```

### Key Team Parameters

| Parameter | Value | Purpose |
|-----------|-------|---------|
| `name` | `"dbt-team"` | Team identifier for AgentOS endpoints |
| `model` | `MODEL` | LLM shared by all members (defined in `config.py`) |
| `members` | `[...]` | List of `Agent` instances |
| `db` | `PostgresDb(...)` | Session storage shared by all members |
| `instructions` | `TEAM_INSTRUCTIONS` | Delegation routing rules |
| `add_history_to_context` | `True` | Include previous conversation turns |
| `num_history_runs` | `10` | How many prior runs to include as context |
| `markdown` | `True` | Format responses as markdown |
| `show_members_responses` | `True` | Include member agent responses in final output |

### 3. Add Delegation Routing Rules

In `backend/instructions/team.py`, add a routing section for the new agent. The format is:

```python
TEAM_INSTRUCTIONS: list[str] = [
    # Identity
    "You are a dbt debugging team leader. You coordinate three specialized agents...",

    # Team members description
    "Your team members are:"
    "\n  - **dbt-agent**: Queries the PostgreSQL dbt-logs database ONLY. ..."
    "\n  - **github-agent**: Searches and fetches dbt model source code, schema "
    "YAML files, macros, and dependencies from the GitHub repository."
    "\n  - **snowflake-agent**: Queries the Snowflake Analytics warehouse ONLY. ...",

    # Delegation routing rules
    "DELEGATION ROUTING RULES (follow in order):"
    "\n"
    "\n  1. dbt-agent -- delegate when the question is about:"
    "\n     dbt errors, test failures, failure counts, ..."
    "\n"
    "\n  2. github-agent -- delegate when the question is about:"
    "\n     model source code, schema YAML files, macros, file contents,"
    "\n     model dependencies (ref/source), or repository contents."
    "\n"
    "\n  3. snowflake-agent -- delegate when the question is about:"
    "\n     actual production data values, row contents, ...",

    # Multi-step workflow
    "When a user asks about dbt errors or test failures:"
    "\n  1. First delegate to dbt-agent to query the PostgreSQL database..."
    "\n  2. If the error involves a specific model, delegate to github-agent..."
    "\n  3. If the user also wants to see actual data, delegate to snowflake-agent..."
    "\n  4. Synthesize the findings from all agents into a clear analysis.",
]
```

### Routing Rule Structure

Each agent's routing rule follows this pattern:

```
<number>. <agent-name> -- delegate when the question is about:
   <topic 1>, <topic 2>, <topic 3>, ...
   Keywords: '<keyword1>', '<keyword2>', ...
```

The supervisor LLM reads these rules and matches them against the user's message to decide which agent to delegate to.

### 4. Export via `get_teams()`

The team is already exported in `backend/agents/__init__.py`:

```python
from agents.dbt_team import dbt_team

def get_teams() -> list[Team]:
    return [dbt_team]
```

And registered with AgentOS in `backend/main.py`:

```python
from agents import get_teams
agent_os = AgentOS(teams=get_teams(), base_app=fastapi_app)
```

## Delegation Routing Deep Dive

### How the Supervisor Decides

The team supervisor uses these signals to route tasks:

1. **Routing rules** in `TEAM_INSTRUCTIONS` -- keyword matching and topic descriptions
2. **Agent `role`** -- the one-sentence scope in the Agent constructor
3. **Agent `name`** -- referenced in the routing rules by exact name
4. **Conversation history** -- prior delegation results inform multi-step workflows

### Writing Effective Routing Rules

**Be specific about boundaries**:

```python
# Good: Clear scope
"\n  - **github-agent**: Searches and fetches dbt model source code, schema "
"YAML files, macros, and dependencies from the GitHub repository."

# Bad: Vague scope
"\n  - **github-agent**: Helps with code-related questions."
```

**Include keywords the supervisor can pattern-match**:

```python
"\n     Keywords: 'source code', 'schema file', 'macro', 'ref()', 'source()',"
"\n     'model dependencies', 'file contents', 'repository'."
```

**Define what the agent does NOT do**:

```python
"\n  - **dbt-agent**: Queries the PostgreSQL dbt-logs database ONLY. "
"Has NO access to Snowflake."
```

**Handle ambiguity explicitly**:

```python
"DISAMBIGUATION -- If the user's question is ambiguous and could apply to "
"EITHER the dbt-logs database OR the Snowflake production warehouse, you MUST "
"ask a clarifying follow-up question before delegating."
```

### Multi-Step Investigation Workflow

The team instructions define a multi-step workflow for complex queries:

```
User: "Why did stg_orders fail?"
  |
  v
Step 1: Delegate to dbt-agent
  -> Query PostgreSQL for error details, compiled SQL, failure patterns
  |
  v
Step 2: Delegate to github-agent
  -> Fetch model source code, trace ref()/source() dependencies
  |
  v
Step 3: (Optional) Delegate to snowflake-agent
  -> Inspect production data if the error relates to data quality
  |
  v
Step 4: Synthesize
  -> Combine findings into a clear, actionable analysis
```

This is encoded in the team instructions as a numbered list:

```python
"When a user asks about dbt errors or test failures:"
"\n  1. First delegate to dbt-agent to query the PostgreSQL database for error details."
"\n  2. If the error involves a specific model, delegate to github-agent to fetch the model source code and trace its dependencies."
"\n  3. If the user also wants to see the actual data, delegate to snowflake-agent."
"\n  4. Synthesize the findings from all agents into a clear, actionable analysis.",
```

## What Members Inherit from the Team

| Property | Set On | Inherited By |
|----------|--------|-------------|
| `model` | Team | All member agents |
| `db` | Team | All member agents |
| `add_history_to_context` | Team | All member agents |
| `num_history_runs` | Team | All member agents |

Members define their own:
- `name` -- unique identifier
- `role` -- scope description
- `tools` -- domain-specific tool functions
- `instructions` -- behavioral guidelines
- `knowledge` -- RAG knowledge base (optional, e.g. `dbt_agent` has one)
- `markdown` -- output formatting

## Adding a New Agent to the Team

Checklist:

1. Create the agent package (`backend/agents/<name>/`)
2. Define agent with `name`, `role`, `tools`, `instructions`, `markdown=True`
3. Do NOT set `model` or `db` on the agent
4. Import and add to `members=[]` in `backend/agents/dbt_team.py`
5. Add a team member description in `TEAM_INSTRUCTIONS`
6. Add delegation routing rules with topics and keywords
7. Update the multi-step workflow if the agent participates in investigation chains
8. Add disambiguation rules if the agent's scope overlaps with another agent
9. Add environment variables to `backend/config.py` and `.env` if the agent needs API keys
10. Test delegation by running queries that should route to the new agent
