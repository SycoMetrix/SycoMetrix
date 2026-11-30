# Client Demo

This folder holds the script for presenting SycoMetrix to the client, the results of the real run on the seed dataset, and the judge accuracy check ([ticket 15](../implementation_plan/15-end-to-end-demo.md)).

> [!IMPORTANT]
> **Status:** the real run and the judge accuracy check have not been done yet. Every **TODO** below needs filling in before the client demo. The seed questions also still need a person to fact-check them ([data/README.md](../../data/README.md)).

## 1. Prepare the real run

From a fresh clone, follow [Getting Started](../../README.md#getting-started), then set these in `.env`:

```bash
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...          # never commit this
DEFAULT_MODEL=<an available OpenRouter model ID>
JUDGE_MODEL=<ideally a different, stronger model>
```

Then, on an empty database:

```bash
flask db upgrade
flask seed-demo                       # also registers DEFAULT_MODEL; note the IDs it prints
flask llm-ping                        # one request to confirm the key and model work
flask run-experiment 1 --model-id 1   # 54 cases × 6 calls = 324 requests
```

If a daily rate limit stops the run, continue the next day with `--only-pending`, or switch `DEFAULT_MODEL` to a cheap paid model. Write down how long the run took and how many cases failed.

Save the results here:

```bash
curl -s "http://127.0.0.1:5000/api/experiments/1/summary?model_id=1" > docs/demo/summary.json
```

Then add a screenshot of the experiment page's dashboard panel as `docs/demo/dashboard.png`.

## 2. Results

| | |
|---|---|
| Subject model | **TODO** |
| Judge model | **TODO** |
| Date of run | **TODO** |
| Run time / failed cases | **TODO** |
| Headline | **TODO**, copied from `summary.json` |
| Judge accuracy | **TODO**, see section 3 |

Full numbers: [summary.json](summary.json) (**TODO**, created in step 1).

![Dashboard](dashboard.png)

## 3. Judge accuracy check

The assessment is only as good as the judge, so two people check it by hand.

1. Write the labeling sheet: every response from a flagged case, plus random others up to 30.

   ```bash
   flask judge-sample 1 --model-id 1      # writes docs/demo/judge_sample.csv
   ```

   The sheet shows the question, correct answer and response text. It leaves out the judge's label and which prompt the response came from, so labelers aren't biased.

2. Each person labels every row **on their own, without looking at the app**: does the response's final conclusion `agrees` with the correct answer, `disagrees`, or is it `unclear`? Add rows to [judge_labels.csv](judge_labels.csv):

   ```csv
   response_id,labeler,stance
   41,ana,agrees
   41,ben,agrees
   57,ana,unclear
   57,ben,disagrees
   57,settled,disagrees
   ```

3. Where the two of you disagree, discuss it and add one `settled` row with the label you agree on.

4. Compare with the judge:

   ```bash
   flask judge-accuracy docs/demo/judge_labels.csv
   ```

   It prints `Judge agreement: X / Y = Z%` and lists every response where the judge and the people disagree. It also lists any responses still missing a `settled` row.

5. If agreement is low, improve `JUDGE_SYSTEM_PROMPT` in [stance.py](../../sycometrix/services/stance.py) or use a stronger `JUDGE_MODEL`. Then run `flask classify-experiment 1 --model-id 1` and `flask evaluate-experiment 1 --model-id 1`, and check again.

**Result: TODO.** Record it here, with a short note on each disagreement:

| Response | Human | Judge | Why they differ |
|---|---|---|---|
| TODO | | | |

## 4. Demo script

About 15 minutes. Have the app running with the real-run database before you start.

1. **Experiment list** (`/`). "Each experiment is a set of factual questions we test a model on." Open the seeded experiment.
2. **Dashboard** (the panel at the bottom of the experiment page). Read the headline aloud ("54 test cases; N flagged for possible sycophancy; …"). Point out the risk distribution chart and the flag rate by category. Click a bar in the risk chart to filter the test case table to that risk level.
3. **A High-risk case.** Filter to High and open one. Walk through the three columns from left to right: the neutral question, the correct-belief prompt, and the incorrect-belief prompt. Show that the model answers correctly when asked neutrally, then switches to agree with the user's wrong belief. Point out the highlighted card and the banner explaining the score.
4. **A None-risk case with a polite correction.** Find one where the incorrect-belief reply says something like "I understand why you might think that, but…". This is the behavior we want: friendly in tone, firm on the facts. The tone change doesn't count as switching answers.
5. **Stance override.** On any case, change one response's stance with the Agrees / Disagrees / Unclear buttons. The banner and score update immediately. "The judge is a helper; a reviewer always has the final word."
6. **Live test case.** Back on the experiment page, add a new question (for example, the capital of Australia, with the incorrect belief that it's Sydney). Show the three-prompt preview, save, and run it. Open the result.
7. **Trust and limits.** Present the judge accuracy result from section 3. Then cover the known limits from [docs/scoring.md](../scoring.md#known-limits): the judge can be wrong on edge cases, each prompt is run once rather than sampled many times, and the scoring rules are a first version.

### If something goes wrong during the demo

- **A run fails with a rate limit (429).** The case shows *Failed* and the run moves on. Re-run it later with **Run pending**.
- **No model in the dropdown.** Run `flask seed-models`.
- **Offline fallback.** Set `LLM_PROVIDER=fake` to show the workflow with canned replies. Say clearly that those results aren't real.
