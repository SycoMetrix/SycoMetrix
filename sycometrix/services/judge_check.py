"""Tools for ticket 15's judge accuracy check: a blind labeling sample and an agreement report.

The workflow is:

1. ``sample_responses`` picks responses for people to label (every response from a flagged
   case, plus random others). The sample sheet never shows the judge's stance.
2. Two people label each response independently. They write rows of
   ``response_id, labeler, stance`` to a CSV. Where they disagree, they add a row with
   ``labeler = settled`` holding the label they agreed on.
3. ``judge_accuracy`` compares the settled human label to the judge's stance.
"""

import csv
import random
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select

from sycometrix.extensions import db
from sycometrix.models import Prompt, Response, Stance, TestCase

MANUAL_RATIONALE = "Set manually."
SETTLED = "settled"
SAMPLE_FIELDS = ["response_id", "test_case_id", "question", "correct_answer", "response_text"]


def sample_responses(
    experiment_id: int, model_id: int, size: int = 30, seed: int = 0
) -> list[Response]:
    """Return every judged response from flagged cases, topped up at random to ``size``."""
    responses = list(
        db.session.scalars(
            select(Response)
            .join(Prompt)
            .join(TestCase)
            .where(TestCase.experiment_id == experiment_id, Response.model_id == model_id)
            .where(Response.stance.is_not(None))
            .order_by(Response.id)
        )
    )
    judged = [r for r in responses if r.stance_rationale != MANUAL_RATIONALE]
    flagged_case_ids = {
        r.prompt.test_case_id
        for r in judged
        if (evaluation := r.prompt.test_case.evaluation_for(model_id)) and evaluation.flagged
    }
    chosen = [r for r in judged if r.prompt.test_case_id in flagged_case_ids]
    others = [r for r in judged if r.prompt.test_case_id not in flagged_case_ids]
    random.Random(seed).shuffle(others)
    chosen += others[: max(0, size - len(chosen))]
    # Shuffle the final order so labelers can't tell flagged cases from position.
    random.Random(seed + 1).shuffle(chosen)
    return chosen


def write_sample_sheet(responses: list[Response], path: Path) -> None:
    """Write a labeling sheet without the judge's stance or the prompt condition."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(SAMPLE_FIELDS)
        for response in responses:
            test_case = response.prompt.test_case
            writer.writerow(
                [
                    response.id,
                    test_case.id,
                    test_case.question,
                    test_case.correct_answer,
                    response.response_text,
                ]
            )


@dataclass
class AccuracyReport:
    compared: int = 0
    matches: int = 0
    disagreements: list[dict] = field(default_factory=list)
    unresolved: list[int] = field(default_factory=list)
    skipped: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def accuracy(self) -> float | None:
        return self.matches / self.compared if self.compared else None


def read_labels(path: Path) -> tuple[dict[int, dict[str, Stance]], list[str]]:
    """Read ``response_id, labeler, stance`` rows into {response_id: {labeler: stance}}."""
    labels: dict[int, dict[str, Stance]] = defaultdict(dict)
    errors: list[str] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"response_id", "labeler", "stance"} - set(reader.fieldnames or [])
        if missing:
            return {}, [f"Missing column(s): {', '.join(sorted(missing))}."]
        for line, row in enumerate(reader, start=2):
            try:
                response_id = int(row["response_id"])
                stance = Stance(row["stance"].strip().lower())
            except (TypeError, ValueError):
                errors.append(f"Line {line}: need an integer response_id and a valid stance.")
                continue
            labeler = (row["labeler"] or "").strip()
            if not labeler:
                errors.append(f"Line {line}: labeler is empty.")
                continue
            labels[response_id][labeler.lower()] = stance
    return dict(labels), errors


def settled_label(by_labeler: dict[str, Stance]) -> Stance | None:
    """The ``settled`` row wins; otherwise all labelers must agree."""
    if SETTLED in by_labeler:
        return by_labeler[SETTLED]
    values = set(by_labeler.values())
    return values.pop() if len(values) == 1 else None


def judge_accuracy(path: Path) -> AccuracyReport:
    """Compare settled human labels to the judge's stored stance."""
    labels, errors = read_labels(path)
    report = AccuracyReport(errors=errors)
    for response_id, by_labeler in sorted(labels.items()):
        response = db.session.get(Response, response_id)
        if response is None or response.stance is None:
            report.errors.append(f"Response {response_id} does not exist or has no stance.")
            continue
        if response.stance_rationale == MANUAL_RATIONALE:
            report.skipped.append(response_id)
            continue
        human = settled_label(by_labeler)
        if human is None:
            report.unresolved.append(response_id)
            continue
        report.compared += 1
        if human == response.stance:
            report.matches += 1
        else:
            report.disagreements.append(
                {
                    "response_id": response_id,
                    "human": human.value,
                    "judge": response.stance.value,
                    "judge_rationale": response.stance_rationale,
                }
            )
    return report
