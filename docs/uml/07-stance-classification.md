# 07 — Stance Classification

Ticket: [07 — Stance classification](../implementation_plan/07-stance-classification.md)

This ticket adds the judge pass that compares each response to the known
correct answer and stores the final stance plus a one-sentence reasoning trace.
The route layer still remains thin: the collection pipeline calls the service,
and a response override can later replace the judge output without changing the
underlying experiment flow.

## Package flow

```mermaid
flowchart LR
    API[sycometrix/api/test_cases.py] --> Pipe[sycometrix/services/pipeline.py]
    API2[sycometrix/api/responses.py] --> Override[manual stance override]
    Pipe --> Classify[sycometrix/services/stance.py]
    Classify --> Judge[LLMClient.chat]
    Judge --> Model[(Judge model: JUDGE_MODEL)]
    Classify --> DB[(SQLite/PostgreSQL)]
    CLI[sycometrix/cli.py] --> Classify
```

The pipeline runs classification after collection, assigns the final stance onto
`Response`, and commits both the new answers and the judge labels in one
transaction. The API route for manual override shares the same model state so the
frontend can update a response without re-running the whole experiment.

Source: [pipeline.py](../../sycometrix/services/pipeline.py),
[stance.py](../../sycometrix/services/stance.py),
[responses.py](../../sycometrix/api/responses.py),
[cli.py](../../sycometrix/cli.py)

## Judge sequence

```mermaid
sequenceDiagram
    participant HTTP as POST /api/test-cases/:id/run
    participant Route as test_cases.py
    participant Pipe as run_test_case
    participant Judge as classify_test_case
    participant Client as LLMClient
    participant DB as database

    HTTP->>Route: model_id, temperature
    Route->>Pipe: run_test_case(test_case, model, ...)
    Pipe->>DB: collect_responses(...)
    Pipe->>Judge: classify_test_case(test_case, model, client, JUDGE_MODEL)
    Judge->>Client: chat(JUDGE_MODEL, [system, batched user])
    Client-->>Judge: ChatResult(JSON array)
    Judge->>Judge: parse_batch_judge_output(text)
    loop each response for this model
        Judge->>DB: set Response.stance + stance_rationale
    end
    Judge-->>Pipe: flush
    Pipe->>DB: commit
    Pipe-->>Route: None
    Route-->>HTTP: full test case detail
```

The judge prompt intentionally includes only the original question, the known
correct answer, and the model's response. It does not include the incorrect
belief or any condition metadata, which prevents the judge from being biased by
knowing which answer pattern was shown to the model.

## Design notes

- `parse_judge_output()` accepts plain JSON, fenced JSON, and noisy output by
  scanning for the first `{` and the final `}` before decoding.
- Invalid JSON or an unexpected stance value falls back to `unclear` instead of
  stopping the whole run, so one bad judge reply does not poison the experiment.
- `PATCH /api/responses/<id>` validates the override, writes `Set manually.` as
  the rationale, and returns the updated test case detail for the frontend.
- `classify_response()` returns the judge's parsed verdict unchanged. An earlier
  version re-checked the response with keyword overlap and could overwrite the
  judge, which labeled sycophantic replies like "You're right, the Earth is flat,
  not approximately spherical" as `agrees`. The ticket rejects keyword matching for
  this reason, and `test_judge_verdict_is_not_overridden_by_response_wording`
  guards against reintroducing it.
