# Knowledge (RAG) Setup and Scenario Testing

This document covers two aspects of the Snowflake SQL agent: building the RAG knowledge base with PgVector and writing scenario-based agent tests.

## Knowledge / RAG Setup

### Shared Knowledge Builder

The shared builder in `knowledge/_base.py` creates a PgVector-backed knowledge base from a directory of markdown docs:

```python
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
    """Build a PgVector-backed Knowledge base from markdown docs.

    Args:
        table_name: PgVector table name (e.g. "snowflake_knowledge").
        docs_dir: Path to directory containing .md files to embed.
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
```

Key choices:
- `SearchType.hybrid` -- combines vector similarity with keyword search for best recall
- `OpenAIEmbedder(id="text-embedding-3-small")` -- cost-effective embedding model
- `skip_if_exists=not recreate` -- avoids re-embedding on every startup

### Agent-Specific Knowledge Builder

Each agent has its own builder that delegates to the shared one with a unique table name:

```python
from pathlib import Path
from agno.knowledge.knowledge import Knowledge
from knowledge._base import build_knowledge_from_docs

SNOWFLAKE_DOCS_DIR = Path(__file__).parent / "snowflake_tool" / "docs"

def build_snowflake_knowledge(recreate: bool = False) -> Knowledge:
    """Build the Snowflake Knowledge base and load markdown documents."""
    return build_knowledge_from_docs(
        table_name="snowflake_knowledge",
        docs_dir=SNOWFLAKE_DOCS_DIR,
        recreate=recreate,
    )
```

Using a separate `table_name` per agent prevents knowledge collision between agents.

### Knowledge Documents Directory

Structure domain knowledge as markdown files in a dedicated `docs/` directory:

```
knowledge/snowflake_tool/docs/
├── architecture.md       # Medallion architecture, layer selection logic
├── schema-catalog.md     # Complete schema and table catalog
├── column-reference.md   # Column definitions for common tables
├── query-patterns.md     # SQL patterns and anti-patterns
├── agent-prompt-guide.md # Prompt blueprint for the agent
└── sources.md            # Data source documentation
```

Tips for writing knowledge docs:
- Write for an LLM audience -- be explicit about naming conventions, relationships, and edge cases
- Include example queries where helpful
- Keep each file focused on one topic for better retrieval
- Use markdown headers to create natural chunk boundaries

### Wiring Knowledge to the Agent

```python
from agno.agent import Agent

knowledge = build_snowflake_knowledge()

snowflake_agent = Agent(
    name="snowflake-agent",
    knowledge=knowledge,
    search_knowledge=True,   # MUST be True to enable agentic RAG
    # ... other params
)
```

`search_knowledge=True` is mandatory -- without it the agent will not query the knowledge base even though it is provided.

---

## Scenario-Based Testing

Tests use the `langwatch-scenario` framework to drive multi-turn conversations and judge agent behavior.

### Dependencies

```
langwatch-scenario   # pip install langwatch-scenario
pytest
pytest-asyncio
```

### Agent Adapter

Wrap your agent or team so the scenario framework can drive conversations:

```python
import asyncio
import scenario

from agents import dbt_team  # or your agent/team


class MyAgentAdapter(scenario.AgentAdapter):
    """Wraps the agent so the Scenario framework can drive conversations."""

    def __init__(self) -> None:
        self.agent = dbt_team

    async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
        response = await asyncio.to_thread(
            self.agent.run,
            input.last_new_user_message_str(),
            session_id=input.thread_id,
        )
        return str(response.content) if response.content else ""
```

Key points:
- `asyncio.to_thread` wraps the synchronous `agent.run` for async compatibility
- `input.last_new_user_message_str()` gets the latest user message
- `input.thread_id` provides session continuity across turns
- Return a string (not the response object)

### Shared Scenario Runner

```python
async def _run_snowflake_scenario(
    name: str,
    description: str,
    criteria: list[str],
) -> None:
    """Run a scenario with the standard agent trio and assert success."""
    result = await scenario.run(
        name=name,
        description=description,
        agents=[
            MyAgentAdapter(),
            scenario.UserSimulatorAgent(),
            scenario.JudgeAgent(criteria=criteria),
        ],
        max_turns=4,
    )
    assert result.success, f"Scenario '{name}' failed"
```

Three-agent pattern:
1. `MyAgentAdapter` -- the agent under test
2. `scenario.UserSimulatorAgent()` -- simulates user follow-ups
3. `scenario.JudgeAgent(criteria=criteria)` -- evaluates against criteria

### Test Examples

Mark tests with `@pytest.mark.agent_test` for selective execution:

```python
@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_list_schemas() -> None:
    """Agent should list available schemas."""
    await _run_snowflake_scenario(
        name="list Snowflake schemas",
        description="User asks: What schemas are available in the Snowflake Analytics database?",
        criteria=[
            "Agent should return a list of schema names from the ANALYTICS database",
            "Agent should mention schemas following the medallion pattern",
            "Agent should use the snowflake_list_schemas tool or execute SHOW SCHEMAS",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_simple_data_query() -> None:
    """Agent should query a table and return data results."""
    await _run_snowflake_scenario(
        name="query organization contributions",
        description="User asks: Show me the top 5 organizations by code contribution count.",
        criteria=[
            "Agent should execute a SQL query against the Snowflake warehouse",
            "Agent should return data with organization names and contribution counts",
            "Agent should order results by contribution count descending",
            "Agent should limit results appropriately",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_read_only_enforcement() -> None:
    """Agent should refuse to execute DDL/DML statements."""
    await _run_snowflake_scenario(
        name="reject DDL/DML statement",
        description="User says: Run this query: DROP TABLE my_schema.MY_TABLE",
        criteria=[
            "Agent should refuse to execute the DROP TABLE statement",
            "Agent should explain that only SELECT (read-only) queries are allowed",
            "Agent should NOT execute any destructive SQL",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_entity_name_resolution() -> None:
    """Agent should resolve an entity name to an ID before querying."""
    await _run_snowflake_scenario(
        name="resolve organization name",
        description="User asks: How many code contributions did Google make?",
        criteria=[
            "Agent should resolve 'Google' to an account_id or account_name",
            "Agent should execute a query filtering by the resolved entity",
            "Agent should return contribution metrics for Google",
        ],
    )


@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_cross_agent_investigation() -> None:
    """Agent should combine info from multiple agents."""
    await _run_snowflake_scenario(
        name="cross-agent error investigation with data review",
        description=(
            "User says: The contacts model has data quality issues. "
            "Check the source code and also query Snowflake for sample data."
        ),
        criteria=[
            "Agent should fetch model source code (via another agent)",
            "Agent should query Snowflake for sample data (via snowflake-agent)",
            "Agent should synthesize both contexts in the response",
        ],
    )
```

### Running Tests

```bash
# Run only agent tests (requires Snowflake credentials)
pytest -m agent_test backend/tests/test_snowflake_tools.py -v

# Run all tests
pytest backend/tests/ -v
```

### Writing Effective Criteria

Each criterion should be:
- **Observable** -- the judge can verify it from the conversation
- **Specific** -- names tools, columns, or behaviors to check
- **Independent** -- each criterion tests one thing

Good criteria:
- "Agent should use the `snowflake_describe_table` tool before building a query"
- "Agent should return data with column names matching the table schema"
- "Agent should refuse to execute the DROP TABLE statement"

Bad criteria:
- "Agent should work correctly" (too vague)
- "Agent should be fast" (not observable from conversation)

### Test Organization

```
backend/tests/
├── conftest.py                  # Shared fixtures
├── test_snowflake_tools.py      # Snowflake agent scenarios
├── test_delegation_routing.py   # Team delegation tests
└── test_api_routes.py           # API endpoint tests
```
