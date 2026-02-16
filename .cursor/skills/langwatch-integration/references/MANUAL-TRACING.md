# Manual Tracing

Use manual tracing when you need finer control beyond `AgnoInstrumentor` auto-instrumentation. Common cases: custom functions, RAG retrievals, direct OpenAI calls, or adding metadata/evaluations to specific operations.

Docs: https://docs.langwatch.ai/integration/python/tutorials/manual-instrumentation

## Traces

A trace represents one end-to-end operation (e.g., handling a user message). Use `@langwatch.trace()` as a decorator or context manager.

### Decorator

```python
import langwatch

@langwatch.trace(name="HandleUserMessage", metadata={"user_id": "u-123", "thread_id": "t-456"})
def handle_message(query: str):
    # Everything inside is captured as one trace
    docs = retrieve_docs(query)
    return generate_answer(query, docs)
```

### Context manager

```python
def handle_message(query: str):
    with langwatch.trace(name="HandleUserMessage", metadata={"user_id": "u-123"}) as current_trace:
        docs = retrieve_docs(query)
        answer = generate_answer(query, docs)
        current_trace.update(output=answer)
        return answer
```

### Key trace parameters

| Parameter | Type | Purpose |
|-----------|------|---------|
| `name` | str | Trace name (defaults to function name) |
| `metadata` | dict | user_id, thread_id, custom key-values |
| `expected_output` | any | Ground truth for evaluation |
| `api_key` | str | Override global key for this trace |
| `skip_root_span` | bool | Don't create automatic root span |
| `disable_sending` | bool | Process but don't send (local debug) |

### Grouping into conversations

Set the same `thread_id` across traces to group them as a conversation in the LangWatch dashboard:

```python
@langwatch.trace(metadata={"thread_id": session_id, "user_id": user_id})
def handle_turn(message: str):
    return agent.run(message)
```

## Spans

Spans represent sub-operations within a trace (LLM call, RAG retrieval, tool execution). Use `@langwatch.span()` as a decorator or context manager.

### Decorator

```python
@langwatch.span(type="rag", name="VectorSearch")
def search_documents(query: str) -> list[dict]:
    # Input (query) and output (return value) auto-captured
    return vector_db.search(query, limit=5)

@langwatch.span(type="llm", name="GenerateAnswer", model="gpt-4o")
def generate_answer(query: str, docs: list[dict]) -> str:
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": query}],
    )
    return response.choices[0].message.content
```

### Context manager

```python
def search_and_answer(query: str):
    with langwatch.span(type="rag", name="Retrieval") as rag_span:
        docs = vector_db.search(query)
        rag_span.update(
            output=docs,
            contexts=[
                RAGChunk(document_id=d["id"], content=d["text"])
                for d in docs
            ],
        )

    with langwatch.span(type="llm", name="Generation", model="gpt-4o") as llm_span:
        answer = call_llm(query, docs)
        llm_span.update(
            output=answer,
            metrics={"input_tokens": 150, "output_tokens": 80},
        )
    return answer
```

### Span types

| Type | Use for |
|------|---------|
| `"llm"` | LLM API calls |
| `"rag"` | RAG retrieval operations |
| `"tool"` | Tool/function execution |
| `"agent"` | Agent-level operations |
| `"embedding"` | Embedding generation |
| `"span"` | Generic (default) |

### Key span parameters

| Parameter | Type | Purpose |
|-----------|------|---------|
| `name` | str | Span name (defaults to function name) |
| `type` | str | Semantic type (see table above) |
| `model` | str | Model identifier (e.g., `"gpt-4o"`) |
| `input` | any | Explicit input (overrides auto-capture) |
| `output` | any | Explicit output (overrides auto-capture) |
| `contexts` | list | RAG chunks (see below) |
| `metrics` | dict | Token counts, cost, custom metrics |
| `capture_input` | bool | Auto-capture function args (default: True) |
| `capture_output` | bool | Auto-capture return value (default: True) |

## Context Accessors

Access the current trace or span from anywhere in a traced call stack:

```python
def some_helper():
    trace = langwatch.get_current_trace()
    if trace:
        trace.update(metadata={"helper_called": True})

    span = langwatch.get_current_span()
    if span:
        span.update(custom_attribute="value")
```

## RAG Context Capture

Attach retrieved documents to a span for RAG analytics:

```python
from langwatch.types import RAGChunk

@langwatch.span(type="rag")
def retrieve(query: str):
    results = vector_db.search(query)

    langwatch.get_current_span().update(
        contexts=[
            RAGChunk(
                document_id=r["id"],
                chunk_id=r.get("chunk_id"),
                content=r["text"],
            )
            for r in results
        ],
    )
    return results
```

## Auto-tracking OpenAI Calls

When using OpenAI directly alongside Agno (not through an Agno agent), auto-track calls within a trace:

```python
from openai import OpenAI

client = OpenAI()

@langwatch.trace(name="DirectOpenAICall")
def call_openai(prompt: str):
    langwatch.get_current_trace().autotrack_openai_calls(client)

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content
```

## Evaluations

### Inline evaluation

Add evaluation results directly to a trace or span:

```python
from langwatch.domain import Evaluation

with langwatch.trace(name="EvaluatedFlow") as current_trace:
    output = run_pipeline(query)

    current_trace.add_evaluation(
        name="Relevance Check",
        status="processed",
        passed=True,
        score=0.92,
        details="Output is relevant to the query.",
    )
```

### Remote evaluation

Trigger a pre-configured evaluator from the LangWatch platform:

```python
with langwatch.trace(name="GuardedFlow") as current_trace:
    output = generate_response(query)

    result = current_trace.evaluate(
        slug="toxicity-check",
        output=output,
        as_guardrail=True,  # Block if fails
    )

    if not result.passed:
        return "I cannot provide that response."
```

### Span-level evaluation

```python
with langwatch.span(type="llm", name="LLMGeneration") as llm_span:
    output = call_llm(query)
    llm_span.update(output=output)

    llm_span.evaluate(
        slug="factuality-check",
        output=output,
        contexts=retrieved_docs,
    )
```

## Metrics and Cost Tracking

LangWatch auto-captures token counts and costs for most providers. For manual tracking:

```python
with langwatch.span(type="llm", name="CustomLLM", model="my-model") as span:
    result = call_custom_llm(prompt)
    span.update(
        output=result,
        metrics={
            "input_tokens": 200,
            "output_tokens": 50,
            "cost": 0.003,
        },
    )
```

## OpenTelemetry Interop

LangWatch spans expose standard OpenTelemetry methods:

```python
from opentelemetry.trace import Status, StatusCode

with langwatch.span(name="RiskyOperation") as span:
    try:
        result = risky_call()
    except Exception as e:
        span.record_error(e)
        span.set_status(Status(StatusCode.ERROR, description=str(e)))
        raise

    span.add_event("Checkpoint", {"stage": "complete"})
    span.set_attributes({"custom.key": "value"})
```

## Exclude Noisy Spans

Filter out health checks or internal spans at setup time:

```python
from langwatch.domain import SpanProcessingExcludeRule

langwatch.setup(
    instrumentors=[AgnoInstrumentor()],
    span_exclude_rules=[
        SpanProcessingExcludeRule(
            field_name="span_name",
            match_value="GET /health",
            match_operation="exact_match",
        ),
        SpanProcessingExcludeRule(
            field_name="span_name",
            match_value="internal.",
            match_operation="starts_with",
        ),
    ],
)
```
