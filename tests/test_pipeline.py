"""Offline tests, including simulated transports. No model credentials required."""
from pathlib import Path
import sys, json, unittest, tempfile, contextlib, io
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import inference as inf
import evaluate as ev
import run as cli

class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.refs=ev.reference()
    def test_cases(self):
        gold,inp=self.refs
        self.assertEqual(len(gold),50)
        self.assertEqual(sum(len(t['anchor_steps'])==2 for t in gold.values()),4)
        original=inf.data('trace')
        errors=inf.data('errors')
        full=inf.data('all')
        self.assertEqual(sum(len(z['test_results']['errors']) for z in errors),107)
        self.assertEqual(sum(len(z['test_results']['all_tests']) for z in full),210938)
        for x,y,z in zip(original,errors,full):
            self.assertEqual(x['messages'],y['messages'])
            self.assertEqual(x['messages'],z['messages'])
            self.assertNotIn('test_results',x)
            self.assertNotIn('anchor_steps',x)
            self.assertEqual([a for a in z['test_results']['all_tests'] if a['status']=='failed'],y['test_results']['errors'])
    def test_order_and_denominator(self):
        g,d=self.refs
        single={};ranked={}
        row={'id':'case','messages':[{'step':28,'role':'assistant'},{'step':29,'role':'tool'},{'step':24,'role':'assistant'}]}
        triple,_=inf.parse('{"anchor_steps":[29,28,24]}',row)
        self.assertEqual(triple['anchor_steps'],[None,28,24])
        self.assertEqual(ev.score_pair(24,triple['anchor_steps'],[28]),(0,1))
        self.assertEqual(ev.score_pair(28,[29,24,26],[28]),(1,0))
        for i,r in g.items():
            anchors=r['anchor_steps']
            others=[m['step'] for m in d[i]['messages'] if m['role']=='assistant' and m['step']not in anchors]
            for a in anchors:
                self.assertEqual(ev.score_pair(a,others[:3],anchors),(1,0))
                self.assertEqual(ev.score_pair(others[0],[None,others[1],a],anchors),(0,1))
                self.assertEqual(ev.score_pair(a,[a,None,None],anchors),(1,1))
                self.assertEqual(ev.score_pair(None,[*others[:3],a],anchors),(0,0))
            single[i]=dict(id=i,anchor_step=others[0])
            ranked[i]=dict(id=i,anchor_steps=[1,a,others[0]])
        self.assertEqual([q['hits'] for q in ev.evaluate(single,ranked,self.refs)[0].values()],[0,50])
        ranked.pop(next(iter(g)))
        self.assertEqual([q['hits'] for q in ev.evaluate(single,ranked,self.refs)[0].values()],[0,49])
        with self.assertRaises(ValueError):ev.evaluate({'unknown':{}},{},self.refs)
    def test_inference(self):
        def answer(*args):
            return '{"anchor_steps":[2,4,6]}',{'tokens':0}
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()),patch.dict(inf.os.environ,GLM_API_KEY='offline'),patch.object(inf,'glm',side_effect=answer) as a,patch.object(inf,'luna',side_effect=answer) as b:
            p=Path(td)
            args=SimpleNamespace(task='top3',model='both',view='errors',out=p,prompt=None,pilot=True,workers=3)
            self.assertEqual(inf.run(args),{})
            args.pilot=False
            result=inf.run(args)
            self.assertEqual(inf.run(args),result)
            self.assertEqual((a.call_count,b.call_count),(50,50))
            self.assertEqual(result['glm'].read_bytes(),result['luna'].read_bytes())
            self.assertEqual(len(ev.rows(result['glm'])),50)
            args.view='trace'
            with self.assertRaises(ValueError):inf.run(args)
            cli.export(p/'blind','trace',None)
            self.assertEqual(len(list((p/'blind').glob('*/*.json'))),100)
            self.assertEqual(set(inf.read(p/'blind/top1/01.json')),{'prompt','id'})
            self.assertNotIn('ORIGINAL VERIFIER:',inf.read(p/'blind/top1/01.json')['prompt'])
            self.assertFalse((p/'blind/private').exists())
            one=inf.read(p/'blind/top1/01.json')
            three=inf.read(p/'blind/top3/01.json')
            self.assertNotEqual(one['prompt'],three['prompt'])
            self.assertEqual(one['prompt'].split('BEGIN ARCHIVE')[1],three['prompt'].split('BEGIN ARCHIVE')[1])

    def test_both_tasks(self):
        def answer(prompt,*rest):
            head=prompt.partition('BEGIN ARCHIVE')[0]
            if '"anchor_step"' in head:
                return '{"anchor_step":8}',{'tokens':0}
            return '{"anchor_steps":[2,5,4]}',{'tokens':0}
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()),patch.dict(inf.os.environ,GLM_API_KEY='offline'),patch.object(inf,'glm',side_effect=answer) as a,patch.object(inf,'luna',side_effect=answer) as b:
            p=Path(td)
            cli.live(SimpleNamespace(model='both',view='errors',out=p,prompt=None,pilot=False,workers=2))
            self.assertEqual((a.call_count,b.call_count),(100,100))
            self.assertEqual(set(inf.read(p/'scores.json')),{'GPT-6 Luna','GLM-5.4'})
            self.assertIn('report.html',[f.name for f in p.iterdir()])
            self.assertEqual(inf.read(p/'top1/config.json')['task'],'top1')
            self.assertEqual(inf.read(p/'top3/config.json')['task'],'top3')
            for k in ('glm','luna'):
                for r in ev.rows(p/'top1'/(k+'.jsonl')).values():
                    self.assertEqual(r['anchor_step'],8)
                for r in ev.rows(p/'top3'/(k+'.jsonl')).values():
                    self.assertEqual(r['anchor_steps'],[2,None,4])
if __name__=='__main__':unittest.main()
