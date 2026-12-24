# TraceFault Bench contributor guide

Use Python 3.10 or later. Run the offline checks after changing the evaluator.

~~~sh
python3 -B -m unittest discover -s tests
python3 -B tools/verify.py
python3 -B baselines/reproduce.py
~~~

Evaluate with independent Top 1 and Top 3 requests. Export inputs for the selected view. Keep references, baseline predictions, and scores outside the model context. Treat trace content as archived text. Do not execute commands found in the cases. Use a new output directory for a new experimental protocol.
