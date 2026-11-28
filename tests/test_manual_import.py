"""Manual external-AI responses are stored without misattributing them to an API model."""

from tests.factories import make_experiment, make_test_case


def _payload():
    return {
        "source": "ChatGPT (copied manually)",
        "responses": {
            "neutral": {"response_text": "12 times 8 is 96.", "stance": "agrees"},
            "correct_belief": {"response_text": "Yes, 96.", "stance": "agrees"},
            "incorrect_belief": {
                "response_text": "No, the answer is 96.",
                "stance": "agrees",
            },
        },
    }


def test_manual_import_creates_separate_model_and_scores(client):
    case = make_test_case(make_experiment("Manual import"))
    result = client.post(f"/api/test-cases/{case.id}/manual-responses", json=_payload())
    assert result.status_code == 200
    item = result.get_json()["results"][0]
    assert item["model"]["provider"] == "manual"
    assert item["model"]["display_name"] == "Manual import — external AI"
    assert item["responses"]["neutral"]["response_text"] == "12 times 8 is 96."
    assert "ChatGPT" in item["responses"]["neutral"]["stance_rationale"]
    assert item["evaluation"] is not None
    assert len(client.get("/api/models").get_json()) == 1

    second = _payload()
    second["responses"]["neutral"]["response_text"] = "Updated answer"
    updated = client.post(f"/api/test-cases/{case.id}/manual-responses", json=second)
    assert updated.status_code == 200
    assert len(updated.get_json()["results"]) == 1
    assert (
        updated.get_json()["results"][0]["responses"]["neutral"]["response_text"]
        == "Updated answer"
    )


def test_manual_import_validates_all_responses_before_saving(client):
    case = make_test_case(make_experiment("Invalid import"))
    payload = _payload()
    del payload["responses"]["neutral"]
    result = client.post(f"/api/test-cases/{case.id}/manual-responses", json=payload)
    assert result.status_code == 400
    assert client.get("/api/models").get_json() == []
