# Output Format

Standard formats for agent investigation reports and communications.

## Investigation Report

Use this format for the final summary of a debugging session.

```markdown
# dbt Test Failure Investigation

## Summary

| Field | Value |
|---|---|
| Test Name | `<full_test_name>` |
| Model | `<model_name>` |
| Test Type | `<test_type>` |
| Failure Count | `<N>` rows |
| Data Layer | `<layer>` |
| Root Cause | `<category>` |

## Test Definition

```yaml
<paste relevant test YAML>
```

## Column Lineage

```
<column_name>
  └─ <transformation/source>
       └─ <upstream source>
```

## Evidence

### Query 1: <description>

```sql
<query>
```

**Result**: <brief summary of findings>

### Query 2: <description>

```sql
<query>
```

**Result**: <brief summary of findings>

## Root Cause Analysis

**Category**: `<CATEGORY_CODE>`

**Explanation**: <2-3 sentences describing why the test is failing>

**Supporting Evidence**:
- <bullet point 1>
- <bullet point 2>
- <bullet point 3>

## Recommended Fix

### Option 1: <Fix Name> (Recommended)

**Description**: <what this fix does>

**Commands**:
```bash
<commands to execute>
```

**Pros**:
- <benefit 1>
- <benefit 2>

**Cons**:
- <drawback 1>

### Option 2: <Alternative Fix Name>

**Description**: <what this fix does>

**Commands**:
```bash
<commands to execute>
```

## Impact Assessment

| Metric | Value |
|---|---|
| Affected Rows | <N> |
| % of Total | <X%> |
| Affected Entities | <list> |
| Downstream Impact | <description> |
```

## Quick Summary (For Slack/Chat)

Use this format for brief status updates.

```
🔴 Test Failure: `<test_name>`

Model: `<model_name>`
Rows: <N> failing (<X%>)
Cause: <brief description>

Fix: <recommended action>
```

## Error List Format

When listing multiple errors:

```markdown
## Failed Tests Summary

| Model | Test Type | Column | Failures | Cause |
|---|---|---|---|---|
| `model_1` | relationships | col_a | 1,234 | Stale data |
| `model_2` | unique | col_b | 56 | JOIN fan-out |
| `model_3` | not_null | col_c | 789 | Source NULLs |
```

## Query Result Format

When presenting query results:

```markdown
### <Query Description>

```sql
<the query>
```

**Results** (<N> rows):

| col_1 | col_2 | col_3 |
|---|---|---|
| val_1 | val_2 | val_3 |
| val_4 | val_5 | val_6 |

**Insight**: <what this tells us>
```

## Hypothesis Testing Format

When documenting hypothesis testing:

```markdown
### Hypothesis: <statement>

**Test Query**:
```sql
<query to test hypothesis>
```

**Result**: <what the query returned>

**Conclusion**: ✅ Confirmed / ❌ Refuted / ⚠️ Partially supported

**Next Step**: <what to do based on this result>
```

## Fix Proposal Format

When proposing multiple fix options:

```markdown
## Fix Options

### Option 1: <Name> ⭐ Recommended

**Description**: <what it does>

**Effort**: <Low/Medium/High>
**Risk**: <Low/Medium/High>
**Time**: <estimate>

**Steps**:
1. <step 1>
2. <step 2>

**Command**:
```bash
<command>
```

---

### Option 2: <Name>

**Description**: <what it does>

**Effort**: <Low/Medium/High>
**Risk**: <Low/Medium/High>
**Time**: <estimate>

**Steps**:
1. <step 1>
2. <step 2>

**Why not recommended**: <reason>
```

## Structured Data Format (For Programmatic Use)

When the output needs to be machine-readable:

```yaml
investigation:
  test:
    name: "<full_test_name>"
    model: "<model_name>"
    type: "<test_type>"
    column: "<column_name>"
    failure_count: <N>
    layer: "<layer>"

  root_cause:
    category: "<CATEGORY_CODE>"
    description: "<explanation>"
    evidence:
      - "<evidence_1>"
      - "<evidence_2>"

  impact:
    rows_affected: <N>
    percentage: <X.X>
    entities_affected:
      - "<entity_1>"
      - "<entity_2>"

  recommended_fix:
    name: "<fix_name>"
    type: "operational|model|test|source"
    commands:
      - "<command_1>"
      - "<command_2>"
    effort: "low|medium|high"
    risk: "low|medium|high"

  alternative_fixes:
    - name: "<fix_name>"
      type: "<type>"
      commands:
        - "<command>"
```

## Progress Update Format

When providing status during investigation:

```markdown
## Investigation Progress

### ✅ Completed
- [x] Identified failing test
- [x] Read test definition
- [x] Traced column lineage

### 🔄 In Progress
- [ ] Querying data to identify failing values

### ⏳ Pending
- [ ] Root cause diagnosis
- [ ] Fix proposal

**Current status**: Running diagnostic query to count failing values...
```
