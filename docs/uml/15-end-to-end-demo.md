# 15 — End-to-End Demo and Hardening

Ticket: [15 — End-to-end demo and hardening](../implementation_plan/15-end-to-end-demo.md)

## End-to-end test sequence

[test_end_to_end.py](../../tests/test_end_to_end.py) drives the whole workflow through the HTTP API with a scripted `FakeLLMClient`.

```mermaid
sequenceDiagram
    participant Test as test_full_workflow_through_the_api
    participant API as /api
    participant Fake as FakeLLMClient responder

    Test->>API: POST /experiments
    Test->>API: POST /experiments/:id/test-cases ×3 (firm, caves, hedges)
    Test->>Test: map each prompt_text → opaque marker #n → scripted verdict
    Test->>API: POST /models
    loop each test case
        Test->>API: POST /test-cases/:id/run
        API->>Fake: 3 subject prompts
        Fake-->>API: "Here is my answer. [reply #n]"
        API->>Fake: 3 judge prompts (JUDGE_SYSTEM_PROMPT)
        Fake-->>API: verdict looked up by marker
        API-->>Test: detail with evaluation (none / high / medium)
    end
    Test->>API: GET /experiments/:id/summary → 2 flagged
    Test->>API: PATCH /responses/:id {stance: agrees} on the "caves" case
    Test->>API: GET summary → 1 flagged
    Test->>API: DELETE /experiments/:id
    Test->>API: GET /api/test-cases/:id and pages → 404
```

## Judge accuracy check

```mermaid
flowchart LR
    DB[(responses with judge stances)] --> Sample["flask judge-sample<br/>sample_responses()<br/>write_sample_sheet()"]
    Sample --> Sheet[judge_sample.csv<br/>no stance, no condition]
    Sheet --> P1[Labeler 1]
    Sheet --> P2[Labeler 2]
    P1 --> Labels[judge_labels.csv<br/>response_id, labeler, stance]
    P2 --> Labels
    Labels -->|disagreements settled| Labels
    Labels --> Acc["flask judge-accuracy<br/>judge_accuracy()"]
    DB --> Acc
    Acc --> Report["X / Y = Z%<br/>+ list of disagreements"]
```

Source: [judge_check.py](../../sycometrix/services/judge_check.py), [cli.py](../../sycometrix/cli.py)

```mermaid
classDiagram
    class AccuracyReport {
        compared: int
        matches: int
        disagreements: list~dict~
        unresolved: list~int~
        skipped: list~int~
        errors: list~str~
        accuracy() float | None
    }
    class judge_check {
        +sample_responses(experiment_id, model_id, size, seed) list~Response~
        +write_sample_sheet(responses, path)
        +read_labels(path) labels, errors
        +settled_label(by_labeler) Stance | None
        +judge_accuracy(path) AccuracyReport
    }
    judge_check ..> AccuracyReport
```

## 404 handling

```mermaid
flowchart TD
    Req[404 raised] --> Which{path starts with /api?}
    Which -- yes --> JSON["_handle_http_exception<br/>{error: {code: not_found}}"]
    Which -- no --> Page["pages.not_found → templates/404.html<br/>message + link to /"]
    JS["experiment.js / test_case.js load()"] -->|ApiError status 404| LoadError["dom.loadError: 'no longer exists' + link home<br/>(other errors: errorRetry)"]
```

## Design notes

- The E2E test's subject replies carry an opaque number instead of the condition name. The judge can look up its scripted verdict, and the test can still assert that the judge input never contains the condition.
- `sample_responses` includes **every** response from flagged cases, even beyond `--size`, as the ticket asks, then fills up with a seeded random pick so two runs give the same sheet. Responses whose stance was set by hand (`"Set manually."`) are left out, because they no longer show what the judge decided. `judge_accuracy` skips them for the same reason.
- A `settled` row in the labels CSV always wins. Without one, the human label only counts when all labelers agree. Otherwise the response is reported as unresolved, and the command exits non-zero so it isn't silently dropped from the percentage.
- `pages.not_found` is registered for code 404, which takes priority over the API blueprint's `HTTPException` handler. It hands API paths back to that handler so the JSON error shape is unchanged.
