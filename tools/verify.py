"""Offline audit of registered inputs and model receipts. No score labels needed."""
import sys, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inference import ROOT, read, sha, data, compose

def verify(cache, prefix=''):
    cfg=read(cache/'config.json')
    rows=data('errors')
    hashes=[sha(compose(x,prefix,'errors',cfg.get('task','top3')).encode()) for x in rows]
    assert cfg['prompts']==hashes and cfg['view']=='errors' and len(hashes)==50
    models={}
    for m in ('glm','luna'):
        calls=[]
        for i,row in enumerate(rows):
            f=cache/'cache'/m/(row['id']+'.json')
            rec=read(f)
            assert rec['prompt_sha256']==hashes[i] and rec['prediction']['id']==row['id']
            u=rec['usage']
            if m=='glm':
                assert u['model']=='glm-5.4'
            else:
                assert u['requested']=='gpt-6-luna' and set(u['reported'])<={'gpt-6-luna'}
            calls.append(rec)
        models[m]=calls
    return models

if __name__=='__main__':
    manifest=read(ROOT/'examples/manifest.json')
    for k,h in manifest['files'].items():
        assert sha((ROOT/k).read_bytes())==h,k
    rows=data('errors')
    for task in ['top1','top3']:
        registry=read(ROOT/'examples'/task/'receipts.json')
        for i,row in enumerate(rows):
            digest=sha(compose(row,'','errors',task).encode())
            for m in ('glm','luna'):
                entry=registry[m][i]
                assert row['id']==entry['id'] and entry['prompt_sha256']==digest
    print('OK: 50 × 2 models × 2 independent prompts and registered files')
