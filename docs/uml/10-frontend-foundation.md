# 10 — Frontend Foundation

Ticket: [10 — Frontend foundation](../implementation_plan/10-frontend-foundation.md)

## Package view

```mermaid
flowchart LR
    subgraph Flask
        Pages[pages.py<br/>pages_bp] --> Base[templates/base.html]
        Base --> Home[templates/experiments.html]
        API[api_bp<br/>/api/*]
    end
    subgraph Browser["Browser (ES modules, no build step)"]
        Experiments[static/js/experiments.js] --> ApiJs[static/js/api.js]
        Experiments --> Dom[static/js/dom.js]
    end
    Home -- script type=module --> Experiments
    ApiJs -- fetch /api/... --> API
```

Source: [pages.py](../../sycometrix/pages.py),
[base.html](../../sycometrix/templates/base.html),
[experiments.html](../../sycometrix/templates/experiments.html),
[api.js](../../sycometrix/static/js/api.js),
[dom.js](../../sycometrix/static/js/dom.js),
[experiments.js](../../sycometrix/static/js/experiments.js)

## Shared modules

```mermaid
classDiagram
    class api_js["api.js"] {
        +ApiError(status, code, message)
        +api(method, path, body) Promise
        +apiGet(path)
        +apiPost(path, body)
        +apiPatch(path, body)
        +apiDelete(path)
    }
    class dom_js["dom.js"] {
        +el(tag, attrs, ...children) Element
        +clear(node)
        +showToast(message, kind)
        +formatDate(value) string
        +riskBadge(value) Element
        +stanceBadge(value) Element
        +errorRetry(node, message, retry)
    }
    class ApiError {
        +status: number
        +code: string
        +message: string
    }
    api_js ..> ApiError : throws on non-2xx
```

## Home page sequence

```mermaid
sequenceDiagram
    participant User
    participant Page as experiments.js
    participant API as /api

    Page->>API: GET /experiments
    API-->>Page: [experiment summaries]
    Page->>Page: build table with el() / textContent
    User->>Page: submit "New experiment"
    Page->>API: POST /experiments {name, description}
    API-->>Page: 201 experiment
    Page->>User: navigate to /experiments/:id
    User->>Page: click Delete (confirm)
    Page->>API: DELETE /experiments/:id
    API-->>Page: 204
    Page->>Page: remove row, showToast()
```

## Design notes

- Flask serves only page shells; every piece of data is fetched by the browser from the JSON API. This keeps one source of truth (the API) for both the UI and scripts.
- `api()` turns the API's `{"error": {code, message}}` shape into a thrown `ApiError`, so callers can show `err.message` and branch on `err.status`.
- `el()` sets text through `textContent` and never uses `innerHTML`, so API and LLM text can't inject markup.
- `base.html` provides the sidebar layout, the `#toast` region used by `showToast`, and a `main_attrs` block that later pages use to pass IDs (`data-experiment-id`, `data-test-case-id`) to their scripts.
