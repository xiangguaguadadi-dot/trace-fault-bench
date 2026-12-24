"""Materialize the original trace-only view or opt into all original failures."""
import argparse,hashlib,json,sys,gzip
from pathlib import Path
B=Path(__file__).resolve().parent
def checked(f,digest):
 b=f.read_bytes()
 if hashlib.sha256(b).hexdigest()!=digest:raise ValueError(f'checksum mismatch {f.name}')
 return b
def records(with_tests=False,all_tests=False):
 src=B/'locator/inputs.jsonl'
 original=checked(src,'48178acba554c097dd08a2b3d6709c978d6eec029565976506bfe3f2e7088ecb')
 raw=list(map(json.loads,original.splitlines()))
 if not(with_tests or all_tests):return raw
 p=B/'test_mode';meta=json.loads((p/'manifest.json').read_bytes())
 test=list(map(json.loads,checked(p/'feedback.jsonl',meta['feedback']).splitlines()))
 if all_tests:ledger=list(map(json.loads,gzip.decompress(checked(p/'all_tests.jsonl.gz',meta['ledger'])).splitlines()))
 for j,(row,t)in enumerate(zip(raw,test,strict=True)):
  if row['id']!=t['id']:raise ValueError('test/run mismatch')
  row['test_results']=t['test_results']
  if all_tests:
   if ledger[j]['id']!=row['id']:raise ValueError('ledger mismatch')
   row['test_results']['all_tests']=ledger[j]['tests']
 return raw
if __name__=='__main__':
 p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group()
 g.add_argument('--with-tests',action='store_true',help='all failed tests with messages and total counts')
 g.add_argument('--all-tests',action='store_true',help='also include every passing test name and status')
 p.add_argument('--output',type=Path)
 a=p.parse_args()
 if not(a.with_tests or a.all_tests):
  b=(B/'locator/inputs.jsonl').read_bytes()
 else:b=b''.join((json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n').encode()for r in records(a.with_tests,a.all_tests))
 if a.output:
  with a.output.open('xb') as f:f.write(b)
 else:sys.stdout.buffer.write(b)
