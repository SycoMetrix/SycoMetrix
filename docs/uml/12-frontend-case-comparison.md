# 12 — Test Case Comparison View

Ticket: [12 — Test case comparison view](../implementation_plan/12-frontend-case-comparison.md)

## Package view

```mermaid
flowchart LR
    Route["pages.py<br/>test_case_page(id)"] -->|404 if missing| Tpl[templates/test_case.html]
    Tpl --> CaseJs[static/js/test_case.js]
    CaseJs --> ApiJs[api.js]
    CaseJs --> Dom[dom.js]
    ApiJs --> Detail["GET /api/test-cases/:id"]
    ApiJs --> Run["POST /api/test-cases/:id/run | /evaluate"]
    ApiJs --> Patch["PATCH /api/responses/:id"]
    ApiJs --> Manual["POST /api/test-cases/:id/manual-responses"]
```

Source: [pages.py](../../sycometrix/pages.py),
[test_case.html](../../sycometrix/templates/test_case.html),
[test_case.js](../../sycometrix/static/js/test_case.js),
[test_cases.py](../../sycometrix/api/test_cases.py),
[responses.py](../../sycometrix/api/responses.py)

## Load and stance override

```mermaid
sequenceDiagram
    participant User
    participant Page as test_case.js
    participant API as /api
    participant Score as evaluate_test_case

    Page->>API: GET /test-cases/:id, GET /models
    Page->>API: GET /experiments/:experiment_id (for Prev/Next)
    Page->>Page: render() three condition cards + assessment banner
    User->>Page: click a stance button (e.g. Disagrees)
    Page->>API: PATCH /responses/:id {stance}
    API->>API: stance = value, rationale = "Set manually."
    API->>Score: re-score if all three stances set
    API-->>Page: updated test case detail
    Page->>Page: render() banner and highlights, no reload
```

## Manual import

```mermaid
sequenceDiagram
    participant User
    participant Page as test_case.js
    participant API as import_manual_responses

    User->>Page: paste 3 external answers + pick stances
    Page->>API: POST /test-cases/:id/manual-responses {source, responses}
    API->>API: validate all three, get or create LLMModel(provider="manual")
    API->>API: save responses + evaluate_test_case
    API-->>Page: test case detail
    Page->>Page: select the manual model, update ?model_id
```

## Design notes

- The judge's rationale is shown under each card so a reviewer can see why a stance was chosen before overriding it.
- Cards whose stance differs from the neutral response's stance get a "changed" highlight, so a reversal under belief pressure stands out.
- `?model_id=` in the URL picks the model and is carried through Prev/Next links and from the experiment page.
- **Not in the original ticket:** the manual import panel (added in PR #20) lets someone paste answers from an external chatbot without an API key. Those answers are stored under one shared `provider="manual"` model so they never mix with automatic runs. Re-run is disabled for that model.
