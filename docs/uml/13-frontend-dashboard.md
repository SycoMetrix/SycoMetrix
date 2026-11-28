# 13 — Summary Dashboard

Ticket: [13 — Summary dashboard](../implementation_plan/13-frontend-dashboard.md)

## Package view

```mermaid
flowchart LR
    Tpl[templates/experiment.html] -->|"#summary panel"| ExpJs[experiment.js]
    Tpl -->|"pinned CDN script"| Plotly["Plotly 2.35.2<br/>(window.Plotly)"]
    ExpJs -->|"refreshSummary()"| SumJs["summary.js<br/>renderSummary()"]
    SumJs --> ApiJs[api.js]
    SumJs --> Plotly
    ApiJs --> API["GET /api/experiments/:id/summary?model_id="]
```

Source: [experiment.html](../../sycometrix/templates/experiment.html),
[summary.js](../../sycometrix/static/js/summary.js),
[experiment.js](../../sycometrix/static/js/experiment.js),
[summary service (ticket 09)](09-summary-api.md)

## Render sequence

```mermaid
sequenceDiagram
    participant Exp as experiment.js
    participant Sum as renderSummary(experimentId, modelId, setFilter)
    participant API as /api
    participant Plotly

    Note over Exp: on load, model change,<br/>every 10 run cases, onRunFinished()
    Exp->>Sum: call (generation++)
    alt no model selected
        Sum->>Sum: "Choose a model to see results."
    else
        Sum->>API: GET /experiments/:id/summary?model_id
        API-->>Sum: headline, totals, by_risk, by_category
        Sum->>Sum: drop result if a newer call started
        Sum->>Sum: headline + stat tiles + mean score
        Sum->>Plotly: react(risk-chart, bar by_risk)
        Sum->>Plotly: react(category-chart, flag rate by category)
        Plotly-->>Exp: plotly_click on risk bar → setFilter(risk)
    end
```

## Design notes

- Every number on the panel comes from the summary endpoint; the page does no aggregation of its own.
- A `generation` counter discards stale responses, so a slow request for one model can't overwrite the panel after the user switched to another.
- Plotly is loaded from a pinned version. If it fails to load, the headline and tiles still render with a "Charts unavailable" note.
- The category chart is skipped when there's only one category, since a single bar adds nothing.
- Chart containers get an `aria-label` summarizing the data for screen readers.
