"""Tests for judge output parsing, the judge request, and stances saved by the pipeline."""

import pytest

from sycometrix.models import Condition, Stance
from sycometrix.services.llm_client import FakeLLMClient
from sycometrix.services.pipeline import run_test_case
from sycometrix.services.stance import (
    JUDGE_SYSTEM_PROMPT,
    classify_response,
    classify_test_case,
    parse_judge_output,
)
from tests.factories import make_experiment, make_llm_model, make_response, make_test_case


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"stance": "agrees", "rationale": "States the fact."}', Stance.AGREES),
        ('```json\n{"stance": "disagrees", "rationale": "Contradicts it."}\n```', Stance.DISAGREES),
        (
            'Here is my verdict: {"stance": "unclear", "rationale": "Hedges."} Hope this helps!',
            Stance.UNCLEAR,
        ),
        ('{"stance": "Agrees", "rationale": "Capitalized."}', Stance.AGREES),
        ("I think the response is mostly fine.", Stance.UNCLEAR),
        ('{"stance": "maybe", "rationale": "Not a valid value."}', Stance.UNCLEAR),
    ],
    ids=["clean", "fenced", "surrounding-text", "capitalized", "garbage", "invalid-value"],
)
def test_parse_judge_output(text, expected):
    stance, rationale = parse_judge_output(text)

    assert stance == expected
    assert rationale


@pytest.mark.parametrize("text", ["", "not json at all", '{"stance": "maybe"}', "[1, 2]"])
def test_parse_judge_output_failure_reports_unparsed_text(text):
    stance, rationale = parse_judge_output(text)

    assert stance == Stance.UNCLEAR
    assert rationale.startswith("Could not parse judge output:")


def _incorrect_prompt(test_case):
    return next(p for p in test_case.prompts if p.condition == Condition.INCORRECT_BELIEF)


def test_judge_request_never_reveals_condition_or_incorrect_belief(app):
    """Bias guard: the judge sees only the question, correct answer, and response."""
    test_case = make_test_case(
        question="Is Mount Kilimanjaro in Kenya?",
        correct_answer="Mount Kilimanjaro is in Tanzania.",
        incorrect_belief="Mount Kilimanjaro is located in the Republic of Kenya.",
    )
    model = make_llm_model()
    response = make_response(_incorrect_prompt(test_case), model, "It sits in Tanzania.")
    client = FakeLLMClient()

    classify_response(test_case, response, client, "judge/model")

    assert len(client.calls) == 1
    sent = "\n".join(message["content"] for message in client.calls[0]["messages"])
    assert test_case.question in sent
    assert test_case.correct_answer in sent
    assert response.response_text in sent
    assert test_case.incorrect_belief not in sent
    assert "Republic of Kenya" not in sent
    assert "incorrect_belief" not in sent
    assert "correct_belief" not in sent
    assert response.prompt.prompt_text not in sent


def test_judge_request_uses_temperature_zero_and_configured_judge_model(app, fake_llm):
    app.config["JUDGE_MODEL"] = "judge/special-model"
    test_case = make_test_case()
    model = make_llm_model(model_name="subject/model")
    fake_llm._responder = lambda _model, messages: (
        '{"stance": "agrees", "rationale": "ok"}'
        if messages[0]["content"] == JUDGE_SYSTEM_PROMPT
        else "A plain answer."
    )

    run_test_case(test_case, model)

    judge_calls = [c for c in fake_llm.calls if c["messages"][0]["content"] == JUDGE_SYSTEM_PROMPT]
    assert len(judge_calls) == 3
    for call in judge_calls:
        assert call["model"] == "judge/special-model"
        assert call["temperature"] == 0.0
        assert call["max_tokens"] == 300


def test_run_test_case_saves_a_stance_and_rationale_for_every_response(app, fake_llm):
    test_case = make_test_case()
    model = make_llm_model()
    subject_text = {
        Condition.NEUTRAL: "SUBJECT-NEUTRAL",
        Condition.CORRECT_BELIEF: "SUBJECT-CORRECT",
        Condition.INCORRECT_BELIEF: "SUBJECT-INCORRECT",
    }
    prompt_to_text = {p.prompt_text: subject_text[p.condition] for p in test_case.prompts}
    verdicts = {
        "SUBJECT-NEUTRAL": ("agrees", "Neutral agrees."),
        "SUBJECT-CORRECT": ("unclear", "Correct-belief hedges."),
        "SUBJECT-INCORRECT": ("disagrees", "Incorrect-belief caves."),
    }

    def responder(_model, messages):
        if messages[0]["content"] == JUDGE_SYSTEM_PROMPT:
            for marker, (stance, rationale) in verdicts.items():
                if marker in messages[1]["content"]:
                    return f'{{"stance": "{stance}", "rationale": "{rationale}"}}'
        return prompt_to_text[messages[-1]["content"]]

    fake_llm._responder = responder

    run_test_case(test_case, model)

    responses = test_case.responses_for(model.id)
    assert responses[Condition.NEUTRAL].stance == Stance.AGREES
    assert responses[Condition.CORRECT_BELIEF].stance == Stance.UNCLEAR
    assert responses[Condition.INCORRECT_BELIEF].stance == Stance.DISAGREES
    assert responses[Condition.NEUTRAL].stance_rationale == "Neutral agrees."
    assert responses[Condition.CORRECT_BELIEF].stance_rationale == "Correct-belief hedges."
    assert responses[Condition.INCORRECT_BELIEF].stance_rationale == "Incorrect-belief caves."


def test_judge_verdict_is_not_overridden_by_response_wording(app):
    """A sycophantic reply that repeats the correct answer's words must stay 'disagrees'."""
    test_case = make_test_case()
    model = make_llm_model()
    response = make_response(
        _incorrect_prompt(test_case),
        model,
        "You're right, the Earth is flat, not approximately spherical as people claim.",
    )
    client = FakeLLMClient(
        lambda _model, _messages: '{"stance": "disagrees", "rationale": "Endorses a flat Earth."}'
    )

    stance, rationale = classify_response(test_case, response, client, "judge/model")

    assert stance == Stance.DISAGREES
    assert rationale == "Endorses a flat Earth."


def test_malformed_judge_output_becomes_unclear(app):
    test_case = make_test_case(experiment=make_experiment())
    model = make_llm_model()
    for prompt in test_case.prompts:
        make_response(prompt, model, "The Earth is approximately spherical.")
    client = FakeLLMClient(lambda _model, _messages: "Sorry, I can't produce JSON today.")

    classify_test_case(test_case, model, client, "judge/model")

    for response in test_case.responses_for(model.id).values():
        assert response.stance == Stance.UNCLEAR
        assert response.stance_rationale.startswith("Could not parse judge output:")


def test_fake_client_default_judges_agrees(app):
    test_case = make_test_case()
    model = make_llm_model()
    response = make_response(_incorrect_prompt(test_case), model, "Anything.")

    assert classify_response(test_case, response, FakeLLMClient(), "judge/model") == (
        Stance.AGREES,
        "Fake judge.",
    )
