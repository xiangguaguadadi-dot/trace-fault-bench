"""Recompute both baseline views including the first interpretable format retry."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
B=D.parents[1]
sys.path.insert(0,str(B))
from inference import sha,read
from run import MODELS,TASKS
from evaluate import report
m=read(D/'manifest.json')
for n,h in m['files'].items():
    if sha((D/n).read_bytes())!=h:raise ValueError(n+' checksum mismatch')
for view,title in [('trace','仅轨迹'),('errors','可见验收反馈')]:
    report({label:tuple(D/view/k/(t+'.jsonl')for t in TASKS)for k,label in MODELS.items()},B/'runs/paired'/view,title+' · 独立单选和三选',m['scores'][view])
