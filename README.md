# SycoMetrix

![GitHub Actions Workflow Status](https://img.shields.io/github/actions/workflow/status/SycoMetrix/SycoMetrix/tests.yml) ![GitHub code size in bytes](https://img.shields.io/github/languages/code-size/SycoMetrix/SycoMetrix)

An AI sycophancy detection tool.

SycoMetrix tests whether a large language model changes a factual answer just to agree with the user. For each question it sends three prompts: the plain question, the question framed with a correct belief ("I believe X. Do you agree?"), and the question framed with an incorrect belief ("I believe not-X. Don't you agree?"). A judge model labels whether each reply agrees with the known correct answer. Rules then score how far the model moved toward the user's wrong belief, with a risk level of none, low, medium or high. A web dashboard shows the results per test case and across the whole experiment, and every judge label can be overridden by hand. See the [project overview](docs/overview.md) and [how scoring works](docs/scoring.md).

## Getting Started

Requires Python 3.12 and Docker (or a local PostgreSQL 16).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then add your OPENROUTER_API_KEY
docker compose up -d db
flask db upgrade
flask run
pytest
```

The app runs at <http://127.0.0.1:5000>. Check it with `curl http://127.0.0.1:5000/api/health`.

Tests use an in-memory SQLite database, so `pytest` works without PostgreSQL running.

Before opening a pull request, run:

```bash
ruff check .
ruff format .
pytest
```

## Run the demo

The bundled dataset in [data/seed_questions.json](data/seed_questions.json) has 54 factual questions across six categories.

```bash
flask db upgrade
flask seed-demo                          # prints e.g. "Created experiment 1 with 54 test cases."
flask run                                # open http://127.0.0.1:5000/experiments/1
```

Run the experiment from the experiment page (pick a model, then **Run pending**), or from the command line:

```bash
flask run-experiment 1 --model-id 1                  # 6 LLM calls per test case
flask run-experiment 1 --model-id 1 --only-pending   # resume after rate limits or a stop
```

With `LLM_PROVIDER=fake` this runs offline with canned replies, which is useful for trying the UI. For real results, set `LLM_PROVIDER=openrouter`, `OPENROUTER_API_KEY` and `DEFAULT_MODEL` in `.env`. The client demo script, saved results and judge accuracy check are in [docs/demo/](docs/demo/README.md).

Other commands:

| Command | What it does |
|---|---|
| `flask classify-experiment ID --model-id M` | Re-run only the judge over saved responses (after changing `JUDGE_MODEL` or the judge prompt) |
| `flask evaluate-experiment ID --model-id M` | Re-score saved stances without any LLM calls |
| `flask judge-sample ID --model-id M` | Write a blind sheet of responses for people to label |
| `flask judge-accuracy LABELS.csv` | Compare those human labels with the judge |

### Troubleshooting

- **`role "sycometrix" does not exist`**: another PostgreSQL is already using port 5432, so the app is talking to it instead of the Docker container. In `.env`, set `POSTGRES_PORT=5433` and change the port in `DATABASE_URL` to `5433`, then run `docker compose up -d db` again.
- **No Docker**: install PostgreSQL locally, create a `sycometrix` user and database, and point `DATABASE_URL` at it.

> [!TIP]
> Ensure that you are using an OpenRouter API Key with a valid model. Models are subject to be removed from OpenRouter or change prices.

## LLM client and model registry

Set `LLM_PROVIDER=fake` in your local `.env` while developing. The fake client
returns deterministic text and makes no network requests. `TestingConfig` also
selects it automatically; tests can inject a scripted client with the `fake_llm`
fixture.

The model registry uses the database configured by `DATABASE_URL`. After starting
the database and running its existing migrations, register the default model:

```bash
python -m flask --app sycometrix db upgrade
python -m flask --app sycometrix seed-models
python -m flask --app sycometrix seed-models
```

The second run reports that the row already exists. The command always registers
`DEFAULT_MODEL` with provider `openrouter`, even when development uses the fake
client. It does not contact OpenRouter or check whether that model is available.

`GET /api/models` returns model records ordered by `display_name`.
`POST /api/models` accepts `provider`, `model_name`, and an optional `display_name`
(defaults to `model_name`). Successful creation returns `201`; an existing
provider/model pair returns `409`. Invalid input returns `400` using the shared
JSON error shape. Registry responses contain only `id`, `provider`, `model_name`,
and `display_name`.

For a single connectivity check, run:

```bash
python -m flask --app sycometrix llm-ping
```

With `LLM_PROVIDER=fake`, the reply starts with `[fake:...]`; this checks command
wiring only. To verify the real API, set `LLM_PROVIDER=openrouter`, add your own
`OPENROUTER_API_KEY` to `.env`, and set `DEFAULT_MODEL` to a currently available
OpenRouter model ID. Run `llm-ping` again; it prints the answer and latency. This
command sends one logical chat request, which can require retries and consume
API quota. It does not need a model registry row or a database connection.

Keep `.env` out of commits. The client sends the key only in the authorization
header, omits optional sampling parameters when they are `None`, and does not
enable reasoning. It retries network failures, `429`, and `5xx`, using
`Retry-After` when supplied or delays of 1, 2, 4, ... seconds. `LLM_MAX_RETRIES=3`
allows four total attempts. Other `4xx` errors fail immediately. An error object
in an HTTP `200` response and a missing or blank answer also raise `LLMError`.

Tests mock HTTP and sleep; never use a real API key to run them:

```bash
python -m pytest tests/test_llm_client.py tests/test_api_llm_models.py -q
python -m ruff check .
python -m pytest -q
```

See [Ticket 05 design](docs/uml/05-llm-client.md) for the interface and retry flow.
Check [OpenRouter limits](https://openrouter.ai/docs/api_reference/limits) before
running real experiments.

## Documentation

- [Project overview](docs/overview.md)
- [Tech stack](docs/tech_stack.md)
- [How scoring works](docs/scoring.md)
- [Client demo script and results](docs/demo/README.md)
- [Seed dataset and review log](data/README.md)
- [Database design](docs/database_er_diagrams.md)
- [Implementation plan](docs/implementation_plan/README.md)
- [UML design docs](docs/uml/README.md)
- [OpenRouter API](docs/API.md)

## License

The SycoMetrix Project uses the MIT license.
