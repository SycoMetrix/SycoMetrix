# 11 — Experiment Page

Ticket: [11 — Experiment page](../implementation_plan/11-frontend-experiment-page.md)

## Package view

```mermaid
flowchart LR
    Route["pages.py<br/>experiment_page(id)"] -->|404 if missing| Tpl[templates/experiment.html]
    Tpl --> ExpJs[static/js/experiment.js]
    ExpJs --> ApiJs[api.js]
    ExpJs --> Dom[dom.js]
    ExpJs --> Summary["summary.js<br/>(ticket 13)"]
    ApiJs --> API["/api/experiments, /api/models,<br/>/api/test-cases/:id/run"]
```

Source: [pages.py](../../sycometrix/pages.py),
[experiment.html](../../sycometrix/templates/experiment.html),
[experiment.js](../../sycometrix/static/js/experiment.js)

## Page state

```mermaid
classDiagram
    class state {
        experiment: ExperimentDetail
        models: LLMModel[]
        selectedModelId: number
        run: RunState
        rowStatus: map~testCaseId, "running" | error~
    }
    class RunState {
        active: bool
        stopRequested: bool
        done: number
        total: number
        failed: number
    }
    state *-- RunState
```

`render()` redraws from `state` via `renderHeader()`, `renderCases()` and `renderRun()`. The selected model is remembered per experiment in `localStorage` (`syco-model-<id>`).

## Run lifecycle

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Running: Run pending / Re-run all (confirm)
    Running --> Running: next case (POST /test-cases/:id/run)
    Running --> Stopping: Stop clicked
    Stopping --> Finished: current case completes
    Running --> Finished: queue empty
    Running --> Finished: 400/404 (fatal)
    Finished --> Idle: reload experiment, onRunFinished()
```

## Sequential run sequence

```mermaid
sequenceDiagram
    participant User
    participant Page as experiment.js run(all)
    participant API as /api
    participant Summary as summary.js

    User->>Page: Run pending (N)
    loop each queued test case, one at a time
        Page->>API: POST /test-cases/:id/run {model_id}
        alt success
            API-->>Page: test case detail (responses + evaluation)
            Page->>Page: update evaluations, clear row status
        else failure (e.g. 502 llm_error)
            API-->>Page: error
            Page->>Page: mark row failed, failed++, continue
        end
        Page->>Page: renderCases(), renderRun() progress
        opt every 10 cases
            Page->>Summary: refreshSummary()
        end
    end
    Page->>API: GET /experiments/:id
    Page->>Summary: onRunFinished() → refreshSummary()
    Page->>User: toast "Run finished: X succeeded, Y failed"
```

## Design notes

- Runs are driven from the browser one test case at a time, so progress is visible, Stop takes effect after the current case, and one failed case doesn't abort the rest. Only 400/404 stop the loop, since they mean the model or case is gone.
- The case filter (`all`, `flagged`, `not-run`, or a risk level) is applied client-side over `experiment.test_cases[].evaluations`. The dashboard's risk chart can set it via `setFilter`.
- The add-test-case form shows a live `preview()` of the three prompts. It mirrors the backend's wording in `services/prompts.py`, but the saved prompts always come from the backend.
