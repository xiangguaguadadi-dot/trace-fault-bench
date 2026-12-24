# DeepSWE-50 dataset card

## Composition

The release contains 50 failed coding-agent trajectories from 32 underlying tasks. A task may contribute multiple runs. The reference set contains 54 implementation anchors. Forty-six traces have one reference step and four have two.

The feedback view includes 107 independently failing test entries. The full ledger contains 210,938 test-status entries across the 50 traces. A test may appear in several runs. Independent verifier outputs accompany the feedback views. Verifier implementations and reference repairs are outside the dataset.

## Records

| File | Record |
| --- | --- |
| `locator/inputs.jsonl` | A trace ID and ordered messages. Messages carry the original step number, role, and visible content. The task appears in the visible messages. |
| `test_mode/feedback.jsonl` | Trace ID, stored verifier failures, and totals. |
| `test_mode/all_tests.jsonl.gz` | Trace ID and stored test names and statuses. |
| `private/anchors.jsonl` | Trace ID and the accepted original assistant step numbers. Load this file only in the scoring process. |

## Intended use and limitations

- Compare methods on the same trace IDs, view, and ranking protocol. Export model-facing inputs and keep the labels and baseline predictions in a separate evaluator context.
- Treat archived commands and tool responses as inert text. The scoring workflow does not execute a trajectory or rerun a task repository.
- Published results are descriptive statistics on this development set. A new study of generalization requires a held-out set split by underlying task or repository.
- The scorer measures exact step agreement. Upstream decisions and downstream effects can explain a fault, but receive credit only when the submitted step matches an accepted implementation anchor.
- Report uncertainty and disagreements about causal attribution separately from step accuracy. A single intervention is evidence about the behaviors covered by the test suite.

The reported counts and score calculations are checked by the offline tests. [Evaluation and scoring instructions](../README.md#evaluation-protocol)
