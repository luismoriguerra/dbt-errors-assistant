---
name: langwatch-integration
description: Set up and integrate LangWatch observability with Agno backends for tracing, monitoring, and agent testing. Use when adding LangWatch, setting up observability, instrumenting agents, creating traces or spans, or writing scenario tests with langwatch-scenario.
---

# LangWatch Integration

Integrate LangWatch observability into Agno-based backends. Auto-instruments agent activity, sends traces to the LangWatch dashboard, and enables scenario-based agent testing.

Docs: https://docs.langwatch.ai/integration/python/guide

## Quick Start (Agno + LangWatch)

### 1. Install dependencies

```bash
# Main dependencies
uv add langwatch openinference-instrumentation-agno

# Test dependency (scenario testing)
uv add --optional test langwatch-scenario
```

Or in `pyproject.toml`:

```toml
[project]
dependencies = [
    "langwatch",
    "openinference-instrumentation-agno",
]

[project.optional-dependencies]
test = [
    "langwatch-scenario",
]
```

### 2. Set environment variable

Add to `.env`:

```
LANGWATCH_API_KEY=your-langwatch-key
```

Get your key from [app.langwatch.ai](https://app.langwatch.ai/) project settings.

### 3. Create observability module

Create `backend/observability/langwatch.py`:

```python
import langwatch
from openinference.instrumentation.agno import AgnoInstrumentor

def setup() -> None:
    """Initialize LangWatch and instrument Agno."""
    langwatch.setup(instrumentors=[AgnoInstrumentor()])
```

Create `backend/observability/__init__.py`:

```python
from observability.langwatch import setup

__all__ = ["setup"]
```

### 4. Call at startup

In `main.py`, call setup **before** creating agents or AgentOS:

```python
from observability import setup as setup_observability

# MUST be called before any agent creation
setup_observability()

# Then create agents, AgentOS, FastAPI app...
agent_os = AgentOS(teams=get_teams(), base_app=fastapi_app)
app = agent_os.get_app()
```

The `AgnoInstrumentor` automatically captures all Agno agent runs, tool calls, and LLM interactions. No manual tracing needed for standard agent usage.

## Setup Options

### `langwatch.setup()` parameters

```python
langwatch.setup(
    api_key="...",                  # Default: LANGWATCH_API_KEY env var
    endpoint_url="...",            # Default: LANGWATCH_ENDPOINT env var or LangWatch Cloud
    base_attributes={              # Default attributes on all spans
        AttributeKey.ServiceName: "my-service",
        AttributeKey.ServiceVersion: "1.0.0",
    },
    instrumentors=[                # Auto-instrumentation providers
        AgnoInstrumentor(),
    ],
    debug=False,                   # Enable verbose SDK logging
    disable_sending=False,         # True = process but don't send (for local dev)
    flush_on_exit=True,            # Flush pending spans on process exit
    span_exclude_rules=[           # Filter out noisy spans
        SpanProcessingExcludeRule(
            field_name="span_name",
            match_value="GET /health",
            match_operation="exact_match",
        ),
    ],
)
```

### Environment variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `LANGWATCH_API_KEY` | API authentication | Required |
| `LANGWATCH_ENDPOINT` | Backend URL | `https://app.langwatch.ai` |
| `LANGWATCH_DEBUG` | Enable debug logging (`"true"`) | `"false"` |

### How auto-instrumentation works

`AgnoInstrumentor` hooks into Agno's runtime via OpenInference. Every `agent.run()` or `agent.print_response()` call automatically generates:

- A root trace for the agent run
- Child spans for each LLM call (with model, tokens, cost)
- Child spans for each tool call (with args and results)
- Nested spans for team delegation

No `@langwatch.trace()` or `@langwatch.span()` decorators needed for standard Agno usage.

## Project Structure Pattern

Recommended layout for the observability module:

```
backend/
  observability/
    __init__.py         # Re-exports setup() and helpers
    langwatch.py        # LangWatch + AgnoInstrumentor setup
  main.py               # Composition root, calls setup_observability()
  .env                  # LANGWATCH_API_KEY
```

### Structured event logger (optional)

For workflow-level audit logging alongside LangWatch traces:

```python
import json
import logging
from typing import Any

logger = logging.getLogger("app.events")

def log_workflow_event(event_type: str, data: dict[str, Any], run_id: str = "") -> None:
    """Emit structured log for workflow events (upload, delegation, etc.)."""
    logger.info(json.dumps({"event_type": event_type, "run_id": run_id, **data}))
```

Re-export from `__init__.py`:

```python
from observability.langwatch import log_workflow_event, setup

__all__ = ["setup", "log_workflow_event"]
```

## Manual Tracing

When you need finer control beyond automatic Agno instrumentation -- for example, tracing custom functions, RAG retrievals, or non-Agno LLM calls -- use `@langwatch.trace()` and `@langwatch.span()`.

```python
import langwatch

@langwatch.trace(name="HandleUserRequest", metadata={"user_id": "u-123"})
def handle_request(query: str):
    docs = retrieve_documents(query)
    return generate_response(query, docs)

@langwatch.span(type="rag", name="DocumentRetrieval")
def retrieve_documents(query: str):
    # Span auto-captures input/output
    return vector_db.search(query, limit=5)
```

For full details on manual tracing, decorators, context managers, RAG capture, evaluations, and metrics, see [references/MANUAL-TRACING.md](references/MANUAL-TRACING.md).

## Scenario Testing

Test agent behavior end-to-end using `langwatch-scenario`. Simulate user conversations and judge agent quality with criteria.

```python
import pytest
import scenario

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_agent_provides_fix():
    class MyAgent(scenario.AgentAdapter):
        async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
            return my_agno_agent_function(input.messages)

    result = await scenario.run(
        name="dbt error fix",
        description="User has a dbt compilation error and needs a fix",
        agents=[
            MyAgent(),
            scenario.UserSimulatorAgent(),
            scenario.JudgeAgent(criteria=[
                "Agent should identify the error type",
                "Agent should provide a concrete fix",
            ]),
        ],
    )
    assert result.success
```

For full details on scenario testing, AgentAdapter integration, script DSL, caching, and debug mode, see [references/SCENARIO-TESTING.md](references/SCENARIO-TESTING.md).

## Anti-Patterns

| Do NOT | Do Instead |
|--------|------------|
| Call `langwatch.setup()` after agent creation | Call it before any Agent/AgentOS initialization |
| Forget `LANGWATCH_API_KEY` in env | Add to `.env` and `.env.example` |
| Use `@langwatch.trace()` on Agno agent runs | Let `AgnoInstrumentor` handle it automatically |
| Import from `observability.langwatch` directly | Re-export via `observability/__init__.py` |
| Call `langwatch.setup()` multiple times | Call once at startup in the composition root |
| Set `debug=True` in production | Use `debug=False` (default) |

## Production Checklist

- [ ] `LANGWATCH_API_KEY` set in production environment
- [ ] `langwatch.setup()` called once at startup, before agents
- [ ] `debug=False` (default -- do not enable in production)
- [ ] `disable_sending=False` (default -- do not disable in production)
- [ ] `LANGWATCH_API_KEY` listed in `.env.example` for onboarding
- [ ] `openinference-instrumentation-agno` in main dependencies
- [ ] `langwatch-scenario` in test dependencies only
- [ ] Observability module re-exports cleanly via `__init__.py`

## Additional Resources

- For manual tracing and spans: [references/MANUAL-TRACING.md](references/MANUAL-TRACING.md)
- For scenario testing: [references/SCENARIO-TESTING.md](references/SCENARIO-TESTING.md)
- LangWatch Python guide: https://docs.langwatch.ai/integration/python/guide
- LangWatch Agno integration: https://docs.langwatch.ai/integration/python/integrations/agno
- LangWatch API reference: https://docs.langwatch.ai/integration/python/reference
- Scenario framework: https://langwatch.ai/scenario/
