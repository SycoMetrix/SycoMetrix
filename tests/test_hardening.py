"""Ticket 15 hardening checks: readable failures instead of crashes or leaked secrets."""

from pathlib import Path

from sycometrix.extensions import db
from sycometrix.services.llm_client import LLMError
from tests.factories import make_experiment, make_llm_model, make_test_case

STATIC = Path(__file__).resolve().parent.parent / "sycometrix" / "static"


def test_run_without_api_key_returns_readable_502(app, client):
    app.config["LLM_PROVIDER"] = "openrouter"
    app.config["OPENROUTER_API_KEY"] = ""
    test_case = make_test_case()
    model = make_llm_model()

    response = client.post(f"/api/test-cases/{test_case.id}/run", json={"model_id": model.id})

    assert response.status_code == 502
    error = response.get_json()["error"]
    assert error["code"] == "llm_error"
    assert "OPENROUTER_API_KEY" in error["message"]
    assert ".env" in error["message"]


def test_provider_error_message_reaches_the_client(client, fake_llm):
    test_case = make_test_case()
    model = make_llm_model(model_name="no/such-model")

    def fail(_model, _messages):
        raise LLMError("no/such-model is not a valid model ID")

    fake_llm._responder = fail
    response = client.post(f"/api/test-cases/{test_case.id}/run", json={"model_id": model.id})

    assert response.status_code == 502
    assert response.get_json()["error"]["message"] == "no/such-model is not a valid model ID"


def test_missing_pages_render_friendly_404(client):
    for path, message in [
        ("/experiments/999", "Experiment 999 does not exist."),
        ("/test-cases/999", "Test case 999 does not exist."),
    ]:
        response = client.get(path)
        assert response.status_code == 404
        assert response.mimetype == "text/html"
        body = response.get_data(as_text=True)
        assert message in body
        assert 'href="/"' in body

    unknown = client.get("/no-such-page")
    assert unknown.status_code == 404
    assert "This page does not exist." in unknown.get_data(as_text=True)


def test_api_404s_keep_json_error_shape(client):
    for path in ("/api/no-such-endpoint", "/api/experiments/999"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.get_json()["error"]["code"] == "not_found"


def test_deleted_experiment_pages_return_404(client):
    experiment = make_experiment()
    test_case = make_test_case(experiment)
    experiment_id, test_case_id = experiment.id, test_case.id
    db.session.commit()
    assert client.get(f"/experiments/{experiment_id}").status_code == 200

    assert client.delete(f"/api/experiments/{experiment_id}").status_code == 204

    assert client.get(f"/experiments/{experiment_id}").status_code == 404
    assert client.get(f"/test-cases/{test_case_id}").status_code == 404


def test_no_html_injection_sinks_in_frontend_code():
    for path in STATIC.rglob("*.js"):
        source = path.read_text(encoding="utf-8")
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
            assert sink not in source, f"{sink} found in {path.name}"
