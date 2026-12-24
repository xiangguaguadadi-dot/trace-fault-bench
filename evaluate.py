"""Offline independent single and three-choice evaluation, equal weight per trajectory."""
from pathlib import Path
import csv, html, io, json
from inference import ROOT, encode, sha, write, data
from ranking import parse, parse_one, score_pair
GOLD_SHA = '25e876006a3460410f20c80e451741608639c0e2d1806d54aeca83c5fdcba8f8'
METRICS = ('Anchor Accuracy@1', 'Anchor Accuracy@3')

def unique(items):
    if len(dict(items))!=len(items):
        raise ValueError('Duplicate JSON field')
    return dict(items)

def rows(path):
    found={}
    with Path(path).open(encoding='utf-8-sig') as f:
        for n,line in enumerate(f,1):
            try:
                r=json.loads(line,object_pairs_hook=unique)
                if type(r)!=dict or type(r.get('id'))!=str or r['id'] in found:
                    raise ValueError
            except ValueError:
                raise ValueError(f'{Path(path).name}: line {n} has invalid JSON, a missing ID, or a duplicate ID') from None
            found[r['id']]=r
    return found

def reference():
    p=ROOT/'private/anchors.jsonl'
    if sha(p.read_bytes())!=GOLD_SHA:
        raise ValueError('Scoring reference checksum mismatch')
    gold=rows(p)
    inputs={r['id']:r for r in data('trace')}
    if gold.keys()!=inputs.keys() or len(gold)!=50:
        raise ValueError('Reference IDs do not match the input set')
    return gold,inputs

def evaluate(single,ranked,ref=None):
    gold,inputs=ref or reference()
    if (single.keys()|ranked.keys())-inputs.keys():
        raise ValueError('Prediction file includes an unknown ID')
    details=[]
    for i,row in inputs.items():
        outcomes=[]
        for source,decoder,field in [(single,parse_one,'anchor_step'),(ranked,parse,'anchor_steps')]:
            record=source.get(i,{})
            p,status=decoder(encode({k:v for k,v in record.items() if k!='id'}),row)
            outcomes.append((p[field],status if record else 'missing'))
        (a,sa),(b,sb)=outcomes
        g=gold[i]['anchor_steps']
        hit1,hit3=score_pair(a,b,g)
        details.append(dict(id=i,reference=g,single=a,prediction=b,raw=ranked.get(i,{}).get('anchor_steps'),
                            status1=sa,status3=sb,top1=hit1,top3=hit3))
    stats={}
    for field,name in zip(('top1','top3'),METRICS):
        n=sum(x[field] for x in details)
        stats[name]={'hits':n,'total':len(details),'accuracy':n/len(details)}
    return stats,details

def display(z):
    return f"{z['accuracy']:.1%} ({z['hits']}/{z['total']})"

def report(paths,out,title,expected=None):
    out=Path(out)
    ref=reference()
    metrics,details={},{}
    for label,(one,three) in paths.items():
        metrics[label],details[label]=evaluate(rows(one),rows(three),ref)
    if expected is not None and expected!=metrics:
        raise ValueError('Recomputed scores differ from the archived scores')
    write(out/'scores.json',json.dumps(metrics,indent=2,ensure_ascii=False)+'\n')
    print(title)
    buf=io.StringIO(newline='')
    w=csv.writer(buf)
    w.writerow(['method','id','reference','single choice','ranked choices','status@1','status@3','hit@1','hit@3'])
    h=html.escape
    summary=[];body=[]
    for label,values in metrics.items():
        records=details[label]
        scores=[display(values[name]) for name in METRICS]
        count=sum(x['status3']=='ok' for x in records)
        count1=sum(x['status1']=='ok' for x in records)
        print(f"{label:<14}  @1 {scores[0]}   @3 {scores[1]}   valid format {count1}/50 · {count}/50")
        summary.append(f'<tr><th>{h(label)}</th><td>{scores[0]}</td><td>{scores[1]}</td><td>{count1}/50 · {count}/50</td></tr>')
        for j,z in enumerate(records,1):
            w.writerow([label,z['id'],z['reference'],z['single'],z['prediction'],z['status1'],z['status3'],z['top1'],z['top3']])
            show=' → '.join(str(value) if value is not None else ('×'+str(z['raw'][slot]) if type(z['raw'][slot])==int else '×') for slot,value in enumerate(z['prediction'])) or ('Missing' if z['status3']=='missing' else 'Invalid list')
            gold=' or '.join(map(str,z['reference']))
            cells=''.join('<td class="yes">Hit</td>' if z[k] else '<td class="no">Miss</td>' for k in ('top1','top3'))
            group=str(z['top1'])+str(z['top3'])
            single=z['single'] if z['single'] is not None else 'Missing'
            if z['status1']!='ok':single='×'+str(single)
            body.append(f'<tr data-group="{group}" data-row="{j}"><td>{j:02} · {h(label)}</td><td><code>{z["id"]}</code></td><td>{gold}</td><td>{single}</td><td>{show}</td>{cells}</tr>')
    write(out/'details.csv','\ufeff'+buf.getvalue())
    page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DeepSWE-50 · Anchor</title>
<style>
*{box-sizing:border-box}body{background:#f4f6fa;color:#152c45;margin:0;font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}main{width:min(1080px,96%);margin:30px auto}section{border:1px solid #d9e4ee;border-radius:14px;background:#fff;padding:clamp(12px,2vw,28px);margin-bottom:20px}h1,h2,p{margin:0 0 14px}h1{font-size:24px}h2{font-size:18px}p{color:#47637b}.box{overflow:auto}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid #e0e7ec}th{color:#315474;background:#f1f6fc}#cases{white-space:nowrap}.yes{color:#016e5a}.no{color:#a44621}select{font:inherit;padding:5px;border-radius:6px;border:1px solid #b5cad8;background:white;color:inherit}small{color:#167669;letter-spacing:1px;font-weight:600}@media(max-width:650px){th,td{padding:7px;font-size:13px}}
</style><main><section><small>TRACEFAULT BENCH / ANCHOR ACCURACY</small>
<h1>"""+h(title)+"""</h1><p>Top 1 and Top 3 use independent responses. A reference match in any Top 3 slot earns a hit. Invalid slots are marked ×.</p>
<div class="box"><table><tr><th>Method</th><th>Anchor Accuracy@1</th><th>Anchor Accuracy@3</th><th>valid format @1 · @3</th></tr>"""+''.join(summary)+"""</table></div></section>
<section><h2>Per-trajectory results</h2><p><label>Filter <select id="pick"><option value="">All</option><option value="11">Both hit</option><option value="01">Top 3 only</option><option value="10">Top 1 only</option><option value="00">Both miss</option></select></label>　<span id="total"></span></p>
<div class="box"><table id="cases"><thead><tr><th>Index and method</th><th>Trace ID</th><th>Reference steps</th><th>Top 1 prediction</th><th>Top 3 predictions</th><th>@1</th><th>@3</th></tr></thead><tbody>"""+''.join(sorted(body,key=lambda x:int(x.split('data-row="')[1].split('"')[0])))+"""</tbody></table></div></section></main>
<script>
const pick=document.querySelector('#pick');function refresh(){let n=0;for(const row of document.querySelectorAll('tbody tr[data-group]')){row.hidden=!!pick.value&&row.dataset.group!==pick.value;if(!row.hidden)n++}document.querySelector('#total').textContent=n+' predictions'}pick.onchange=refresh;refresh()
</script></html>"""
    write(out/'report.html',page)
    print(out/'report.html')
    return metrics
