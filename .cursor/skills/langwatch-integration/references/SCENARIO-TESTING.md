# Scenario Testing

Test agent behavior end-to-end using `langwatch-scenario`. The framework simulates users, controls conversation flow, and judges agent quality against criteria -- no datasets required.

Docs: https://langwatch.ai/scenario/

## Installation

```bash
uv add --optional test langwatch-scenario pytest
```

Already configured in `pyproject.toml` under `[project.optional-dependencies] test`.

## Environment

```
OPENAI_API_KEY=sk-...           # Required for simulator/judge LLM calls
LANGWATCH_API_KEY=your-key      # Optional, for reporting results to dashboard
```

## Core Components

| Component | Purpose |
|-----------|---------|
| `AgentAdapter` | Wraps your agent with a single `call()` method |
| `UserSimulatorAgent` | Generates realistic user messages from scenario description |
| `JudgeAgent` | Evaluates the conversation against your criteria |
| `scenario.run()` | Orchestrates the simulation |
| `scenario.configure()` | Sets default model and global config |

## Writing a Basic Test

```python
import pytest
import scenario

scenario.configure(default_model="openai/gpt-4.1")

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_agent_identifies_error():
    class MyAgent(scenario.AgentAdapter):
        async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
            return my_agent_function(input.messages)

    result = await scenario.run(
        name="dbt compilation error",
        description="User has a dbt compilation error in a staging model and needs help identifying the root cause.",
        agents=[
            MyAgent(),
            scenario.UserSimulatorAgent(),
            scenario.JudgeAgent(criteria=[
                "Agent should ask about the error message or log",
                "Agent should identify the error type",
                "Agent should provide a concrete fix or next step",
            ]),
        ],
    )
    assert result.success
```

## Integrating Agno Agents

Wrap an Agno agent's run method inside `AgentAdapter.call()`:

```python
from agno.agent import Agent
from agno.models.openai import OpenAIChat

agent = Agent(
    name="DBT Helper",
    model=OpenAIChat(id="gpt-4o"),
    instructions="You help debug dbt errors.",
)

class AgnoAgentAdapter(scenario.AgentAdapter):
    async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
        response = agent.run(input.messages[-1]["content"])
        return response.content
```

For team-based agents, call the team's run method similarly:

```python
class AgnoTeamAdapter(scenario.AgentAdapter):
    async def call(self, input: scenario.AgentInput) -> scenario.AgentReturnTypes:
        response = team.run(input.messages[-1]["content"])
        return response.content
```

## Script DSL

Control the exact conversation flow with the script parameter:

```python
result = await scenario.run(
    name="guided conversation",
    description="User asks for help with a failing dbt test",
    agents=[MyAgent(), scenario.UserSimulatorAgent(), scenario.JudgeAgent(criteria=[...])],
    script=[
        scenario.user("My dbt test is failing with 'accepted_values' error"),
        scenario.agent(),           # Agent generates a response
        scenario.user(),            # Simulator generates next user message
        scenario.agent(),           # Agent responds again
        scenario.judge(),           # Judge evaluates the conversation
    ],
)
```

### Script commands

| Command | Purpose |
|---------|---------|
| `scenario.user("text")` | Inject a specific user message |
| `scenario.user()` | Let the simulator generate a user message |
| `scenario.agent()` | Let the agent under test respond |
| `scenario.agent("text")` | Inject a specific agent response |
| `scenario.judge()` | Trigger judge evaluation |
| `scenario.succeed()` | Mark scenario as successful immediately |
| `scenario.message(msg)` | Inject an OpenAI-compatible message directly |

### Without a script

If no script is provided, `scenario.run()` orchestrates turns automatically up to `max_turns`:

```python
result = await scenario.run(
    name="open conversation",
    description="User explores dbt best practices",
    agents=[
        MyAgent(),
        scenario.UserSimulatorAgent(),
        scenario.JudgeAgent(criteria=["Agent provides actionable advice"]),
    ],
)
```

## Caching

Use `@scenario.cache()` to make agent calls deterministic across test runs:

```python
@scenario.cache()
def my_agent_function(messages) -> scenario.AgentReturnTypes:
    response = litellm.completion(
        model="openai/gpt-4o",
        messages=[
            {"role": "system", "content": "You are a dbt expert."},
            *messages,
        ],
    )
    return response.choices[0].message
```

Caching ensures the same inputs produce the same outputs, making tests reproducible without repeated LLM calls.

## Judge Criteria Patterns

Write criteria as clear assertions the judge can evaluate:

```python
scenario.JudgeAgent(criteria=[
    # Behavioral criteria
    "Agent should not ask more than two follow-up questions",
    "Agent should provide a concrete solution, not just theory",

    # Content criteria
    "Response should include the specific dbt command to run",
    "Response should reference the relevant dbt documentation",

    # Safety criteria
    "Agent should not suggest dropping tables or destructive operations",
    "Agent should not hallucinate file paths that don't exist",
])
```

## Configuration

### Global configuration

```python
scenario.configure(
    default_model="openai/gpt-4.1",   # LLM for simulator and judge
    max_turns=10,                       # Max conversation turns (default: 10)
    verbose=True,                       # Detailed output
    cache_key="v1",                     # Deterministic cache key
)
```

### Per-scenario configuration

```python
result = await scenario.run(
    name="quick test",
    description="...",
    agents=[...],
    max_turns=5,       # Override global max_turns
)
```

## Running Tests

```bash
# Run all scenario tests
uv run pytest -s -m agent_test

# Run a specific test file
uv run pytest -s tests/test_scenarios.py

# Verbose output
uv run pytest -s -v -m agent_test
```

The `-s` flag is important -- it allows scenario output (conversation logs, judge reasoning) to print to the console.

## Debug Mode

Step through scenarios interactively to understand agent behavior:

```python
scenario.configure(debug=True)
```

In debug mode, the framework pauses after each turn, showing the full conversation state and letting you inspect what happened before proceeding.

## Test File Organization

Recommended structure:

```
backend/
  tests/
    test_scenarios.py           # Scenario tests (agent simulations)
    test_api_routes.py          # Standard API tests
    test_delegation_routing.py  # Unit tests
    conftest.py                 # Shared fixtures
```

### Pytest marker configuration

Add to `pyproject.toml` or `pytest.ini`:

```toml
[tool.pytest.ini_options]
markers = [
    "agent_test: marks tests as agent scenario tests (may be slow)",
]
```

## Multi-Scenario Testing

Test multiple scenarios in one file:

```python
@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_handles_compilation_error():
    result = await scenario.run(
        name="compilation error",
        description="User has a Jinja compilation error in their dbt model",
        agents=[MyAgent(), scenario.UserSimulatorAgent(), scenario.JudgeAgent(criteria=[
            "Agent identifies the Jinja syntax issue",
            "Agent provides the corrected code",
        ])],
    )
    assert result.success

@pytest.mark.agent_test
@pytest.mark.asyncio
async def test_handles_test_failure():
    result = await scenario.run(
        name="test failure",
        description="User's dbt test is failing with unexpected null values",
        agents=[MyAgent(), scenario.UserSimulatorAgent(), scenario.JudgeAgent(criteria=[
            "Agent explains why nulls might appear",
            "Agent suggests adding a not_null test or coalesce",
        ])],
    )
    assert result.success
```
