# Frozen baseline predictions

Run `python3 baselines/reproduce.py` from the repository root. It checks the published prediction hashes and recomputes the two metrics. Each method, view, and rank limit has its own JSONL file. The archive includes direct runs and historical RCA-assisted comparisons. Direct inference can be rerun from the benchmark CLI. RCA-assisted results here are reproducible by offline scoring of the frozen predictions.

The `trace` view retains the failed agent's own test activity and withholds independent verifier results. The `errors` view adds the stored failure messages and test totals. Flash has archived predictions in the trace view.
