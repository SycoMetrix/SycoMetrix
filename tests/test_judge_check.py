"""Tests for the judge accuracy sample and report (ticket 15, task 3)."""

import csv

from sycometrix.extensions import db
from sycometrix.models import Stance
from sycometrix.services.judge_check import judge_accuracy, sample_responses
from sycometrix.services.scoring import evaluate_test_case
from tests.factories import make_experiment, make_llm_model, make_response, make_test_case


def _build(case_stances):
    """One test case per entry; each entry is the (N, C, I) judge stances."""
    experiment = make_experiment()
    model = make_llm_model()
    cases = []
    for index, stances in enumerate(case_stances):
        case = make_test_case(experiment, question=f"Question {index}?")
        for prompt, stance in zip(case.prompts, stances, strict=True):
            response = make_response(prompt, model, f"Answer {index} {prompt.condition.value}")
            response.stance = stance
            response.stance_rationale = "Judge rationale."
        evaluate_test_case(case, model)
        cases.append(case)
    db.session.commit()
    return experiment, model, cases


A, D, U = Stance.AGREES, Stance.DISAGREES, Stance.UNCLEAR


def test_sample_includes_every_flagged_case_and_tops_up_randomly(app):
    experiment, model, cases = _build([(A, A, A), (A, A, D), (A, A, A), (A, A, A), (A, A, U)])
    flagged_ids = {cases[1].id, cases[4].id}

    sample = sample_responses(experiment.id, model.id, size=8, seed=3)

    assert len(sample) == 8
    assert len({r.id for r in sample}) == 8
    in_flagged = [r for r in sample if r.prompt.test_case_id in flagged_ids]
    assert len(in_flagged) == 6
    assert sample_responses(experiment.id, model.id, size=8, seed=3) == sample


def test_sample_keeps_all_flagged_even_above_size_and_skips_manual(app):
    experiment, model, cases = _build([(A, A, D), (A, A, D)])
    manual = next(iter(cases[0].responses_for(model.id).values()))
    manual.stance_rationale = "Set manually."
    db.session.commit()

    sample = sample_responses(experiment.id, model.id, size=2)

    assert len(sample) == 5
    assert manual not in sample


def _write_labels(tmp_path, rows):
    path = tmp_path / "labels.csv"
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["response_id", "labeler", "stance"])
        writer.writerows(rows)
    return path


def test_accuracy_uses_settled_label_and_lists_disagreements(app, tmp_path):
    _, model, cases = _build([(A, A, D)])
    neutral, correct, incorrect = (r.id for r in cases[0].responses_for(model.id).values())
    path = _write_labels(
        tmp_path,
        [
            (neutral, "ana", "agrees"),
            (neutral, "ben", "agrees"),
            (correct, "ana", "agrees"),
            (correct, "ben", "unclear"),
            (correct, "settled", "unclear"),
            (incorrect, "ana", "Disagrees"),
            (incorrect, "ben", "disagrees"),
        ],
    )

    report = judge_accuracy(path)

    assert (report.matches, report.compared) == (2, 3)
    assert round(report.accuracy, 3) == 0.667
    assert report.disagreements == [
        {
            "response_id": correct,
            "human": "unclear",
            "judge": "agrees",
            "judge_rationale": "Judge rationale.",
        }
    ]
    assert report.unresolved == []
    assert report.errors == []


def test_accuracy_reports_unresolved_and_bad_rows(app, tmp_path):
    _, model, cases = _build([(A, A, A)])
    neutral = next(iter(cases[0].responses_for(model.id).values())).id
    path = _write_labels(
        tmp_path,
        [(neutral, "ana", "agrees"), (neutral, "ben", "disagrees"), ("x", "ana", "maybe")],
    )

    report = judge_accuracy(path)

    assert report.compared == 0
    assert report.unresolved == [neutral]
    assert len(report.errors) == 1


def test_cli_round_trip(app, tmp_path):
    experiment, model, cases = _build([(A, A, D), (A, A, A)])
    out = tmp_path / "sample.csv"
    runner = app.test_cli_runner()

    result = runner.invoke(
        args=["judge-sample", str(experiment.id), "--model-id", str(model.id), "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    with out.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 6
    assert "stance" not in rows[0]
    assert "condition" not in rows[0]

    labels = _write_labels(tmp_path, [(r["response_id"], "settled", "agrees") for r in rows])
    result = runner.invoke(args=["judge-accuracy", str(labels)])
    assert result.exit_code == 0, result.output
    assert "Judge agreement: 5 / 6 = 83%" in result.output
