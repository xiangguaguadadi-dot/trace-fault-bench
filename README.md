# TraceFault Bench

**Error-anchor localization in failed coding-agent trajectories**

[![Benchmark checks](https://github.com/xiangguaguadadi-dot/trace-fault-bench/actions/workflows/check.yml/badge.svg)](https://github.com/xiangguaguadadi-dot/trace-fault-bench/actions/workflows/check.yml)

[Method](#method) · [Protocol](#evaluation-protocol) · [Baselines](#baselines) · [Reproduce](#reproduce)

TraceFault Bench evaluates whether a model can identify the assistant step that introduced a defect into a failed coding attempt. The **DeepSWE-50** release contains **50 real failure trajectories across 32 tasks** and **54 reference implementation anchors**. The two main input views measure how localization changes when independent test feedback is available.

## Method

![Error-anchor localization, bidirectional dependency tracing, and constrained counterfactual replay on D23](docs/method-workflow.png)

[Open the full-resolution figure](docs/method-workflow.png)

The figure shows the labeling and validation workflow used in dataset development. It starts with independent proposals, anonymous voting, blind reviews, and checks against the original trace. From the implementation anchor, the analysis traces adopted decisions backward and follows calls, edits, and data dependencies forward. Constrained replay varies the relevant edits while holding the base repository, environment, and tests fixed.

In **D23**, a `psd-tools` case, the original submission passed 1,015 of 1,024 tests. Intervening at the implementation anchor alone restored one test. The downstream change restored six. Combining both restored all nine, including two that recovered only under the joint intervention. The replay supports the implementation-level dependency. The upstream outline remains an uncertain attribution.

## Evaluation protocol

| View | Model input |
| --- | --- |
| `trace` | Task, failed trajectory, and the agent’s own visible test activity. Independent verifier feedback is withheld. |
| `errors` | The same input plus stored failing-test details and pass totals. |
| `all` | The feedback view plus all stored test names and statuses. Evaluate and report this view separately. |

- **Anchor Accuracy@1** scores the output of an independent single-choice request.
- **Anchor Accuracy@3** scores a separate request for three ranked assistant steps. Any of the first three candidates matching a reference anchor scores one hit.
- **Reference labels** mark implementation steps. Four traces have two valid anchors. Either counts as a hit. Every trajectory has equal weight and the denominator for each metric is 50.
- **Answer handling** preserves rank positions. Invalid slots contribute no hit. Retry an unparseable reply in the same view before scoring. Retain the first interpretable answer, including a parseable but incorrect choice.

Each request starts with a fresh context. Since @1 and @3 are generated independently, the @3 score can be lower. Export the model-facing prompts and give the model access to that export alone. The repository includes reference labels for scoring. These trajectories have been used in development and do not constitute an unseen holdout.

## Baselines

All cells use the same 50 trajectories. Percentages are followed by hit counts. Dashes indicate a combination for which a prediction file is unavailable.

| Model and method | Trace @1 | Trace @3 | Test feedback @1 | Test feedback @3 |
| --- | ---: | ---: | ---: | ---: |
| GLM-5.4 · Direct | 70% (35/50) | 80% (40/50) | 90% (45/50) | 96% (48/50) |
| GLM-5.4 · RCA-assisted | 70% (35/50) | 84% (42/50) | 94% (47/50) | 96% (48/50) |
| GPT-6 Luna · Direct | 56% (28/50) | 76% (38/50) | 62% (31/50) | 76% (38/50) |
| GPT-6 Luna · RCA-assisted | 48% (24/50) | 74% (37/50) | 58% (29/50) | 80% (40/50) |
| GLM-5.3-Flash · Direct | 60% (30/50) | 56% (28/50) | — | — |
| GLM-5.3-Flash · RCA-assisted | 64% (32/50) | 58% (29/50) | — | — |

The table uses frozen predictions after format retries. The Luna runs selected the model through the CLI. Its receipts do not separately attest to the provider-side model. [Prediction files and verification manifest](baselines/)

## Reproduce

Use Python 3.10 or later. Offline scoring requires no dependencies, credentials, or containers.

~~~sh
python3 baselines/reproduce.py
python3 -m unittest discover -s tests
python3 tools/verify.py
~~~

The baseline command generates an HTML report, a JSON score summary, and per-trajectory CSV in `runs/baselines/`. Historical first-response results are also available through `python3 run.py replay`.

### Evaluate your method

~~~sh
python3 run.py export --view trace --out blind-trace
python3 run.py score top1.jsonl top3.jsonl --out runs/my-method
~~~

Submit one JSON object per trajectory in each file. Use the original ID from the exported task. The following uses an illustrative ID and step numbers.

`top1.jsonl`

~~~json
{"id":"demo","anchor_step":36}
~~~

`top3.jsonl`

~~~json
{"id":"demo","anchor_steps":[36,42,26]}
~~~

For a fresh online direct baseline, the runner reads `GLM_API_KEY` from the environment or prompts for it in an interactive terminal. Start with `--pilot` to check connectivity. Reuse an output directory to resume the same run.

~~~sh
python3 run.py run --model flash --view trace --out runs/flash-trace
~~~

## Files

| Path | Contents |
| --- | --- |
| `locator/inputs.jsonl` | Ordered trace messages with original assistant step numbers |
| `test_mode/` | Stored independent test feedback and test-status ledger |
| `private/anchors.jsonl` | Reference labels for the scorer |
| `prompts/` | Independent Top 1 and Top 3 prompts |
| `baselines/` | Frozen predictions, hashes, and score reproduction |
| `docs/method-workflow.png` | Full-resolution labeling and replay figure |
| `docs/dataset-card.md` | Composition, field definitions, and evaluation limitations |
