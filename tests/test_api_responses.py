"""Tests for PATCH /api/responses/<id> stance overrides."""

import pytest

from sycometrix.extensions import db
from sycometrix.models import Condition, Response, Stance
from tests.factories import make_llm_model, make_response, make_test_case


def _response_with_stance(stance: Stance = Stance.AGREES) -> Response:
    test_case = make_test_case()
    model = make_llm_model()
    prompt = next(p for p in test_case.prompts if p.condition == Condition.INCORRECT_BELIEF)
    response = make_response(prompt, model, "The Earth is flat.", stance)
    response.stance_rationale = "Judge said so."
    db.session.commit()
    return response


def test_override_sets_stance_and_returns_test_case_detail(client):
    response = _response_with_stance(Stance.AGREES)

    result = client.patch(f"/api/responses/{response.id}", json={"stance": "disagrees"})

    assert result.status_code == 200
    payload = result.get_json()
    assert payload["id"] == response.prompt.test_case_id
    assert {"question", "prompts", "results"} <= payload.keys()
    saved = payload["results"][0]["responses"]["incorrect_belief"]
    assert saved["stance"] == "disagrees"
    assert saved["stance_rationale"] == "Set manually."

    db.session.expire_all()
    stored = db.session.get(Response, response.id)
    assert stored.stance == Stance.DISAGREES
    assert stored.stance_rationale == "Set manually."


@pytest.mark.parametrize("body", [{"stance": "maybe"}, {"stance": 1}, {}])
def test_override_rejects_invalid_stance(client, body):
    response = _response_with_stance(Stance.AGREES)

    result = client.patch(f"/api/responses/{response.id}", json=body)

    assert result.status_code == 400
    assert result.get_json()["error"]["code"] == "validation_error"
    db.session.expire_all()
    assert db.session.get(Response, response.id).stance == Stance.AGREES


def test_override_unknown_response_returns_404(client):
    result = client.patch("/api/responses/9999", json={"stance": "agrees"})

    assert result.status_code == 404
    assert result.get_json()["error"]["code"] == "not_found"
