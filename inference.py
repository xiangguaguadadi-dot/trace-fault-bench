"""Single-attempt prompt and GLM transport. Never reads scoring material."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib import error, request
from contextlib import contextmanager
import hashlib, json, os, getpass, time, re, sys, tempfile
from inputs import records
ROOT = Path(__file__).resolve().parent
ENDPOINT = 'https://open.bigmodel.cn/api/coding/paas/v4/chat/completions'
PARAMS = dict(model='glm-5.4',temperature=.15,stream=False,thinking={'type':'enabled'},
              reasoning_effort='low',max_tokens=24576)
GLM_MODELS = {'glm':'glm-5.4','flash':'glm-5.3-flash'}


def encode(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(text.encode('utf-8'))
    os.replace(f.name, p)

def compose(row, prefix, view, task_name="top3"):
    task=(ROOT/('prompts/top1.txt' if task_name=='top1' else 'prompts/direct.txt')).read_text(encoding='utf-8')
    evidence='BEGIN ARCHIVE\n'+'\n\n'.join(
        f"STEP {m['step']} | {m['role']}\n{m['content']}" for m in row['messages']
    )+'\nEND ARCHIVE'
    if view=='trace':
        task=task.replace('and original verifier feedback below','below without external test feedback')
        tail='This attempt failed. No independent test feedback is provided.'
    else:
        scope='all failed tests, totals for passed tests' if view=='errors' else 'all test statuses and failure details'
        evidence+='\nORIGINAL VERIFIER: '+scope+'. Each error has a test ordinal, not an agent step.\n'+encode(row['test_results'])
        tail='END VERIFIER.'
    return prefix+task+'\n'+evidence+'\n'+tail+' Return only the specified JSON object now.'

def data(view):
    return records(view=='errors',view=='all')

from ranking import parse, parse_one

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def glm(prompt, key, model):
    body=encode({**PARAMS,'model':model,'messages':[{'role':'user','content':prompt}]}).encode()
    if key.encode() in body:
        raise ValueError('请求文本含密钥，已停止')
    req=request.Request(ENDPOINT, body, headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    for attempt in range(3):
        try:
            with request.build_opener(NoRedirect()).open(req, timeout=850) as r:
                out=json.load(r)
            break
        except error.HTTPError as exc:
            if exc.code not in (429,502,503,504) or attempt==2:
                raise RuntimeError(f'智谱返回 HTTP {exc.code}，可在排查后续跑') from None
            delay=90 if exc.code==429 else 10*(attempt+1)
            print(f'HTTP {exc.code}，等待 {delay} 秒再试',flush=True)
            time.sleep(delay)
        except (OSError,ValueError) as exc:
            raise RuntimeError(f'未收到有效回执 ({type(exc).__name__})，请检查网络后续跑') from None
    if out.get('model')!=model:
        raise RuntimeError('返回模型名与请求不一致，停止计分')
    choice=out['choices'][0]
    return choice['message'].get('content') or '',dict(
        model=model,finish=choice.get('finish_reason'),attempts=attempt+1,
        tokens=out.get('usage',{}).get('total_tokens'))

@contextmanager
def exclusive(out):
    out.mkdir(parents=True,exist_ok=True)
    flag=out/'RUNNING'
    try:
        flag.mkdir()
    except FileExistsError:
        raise ValueError('同目录已有任务。若异常退出，确认已停后移除空 RUNNING 目录。') from None
    try:
        yield
    finally:
        flag.rmdir()


import shutil, subprocess
def luna(prompt):
    cli=os.environ.get('CODEX_BIN') or shutil.which('codex')
    if not cli:
        raise RuntimeError('请先安装并登录 Codex CLI，或设置 CODEX_BIN')
    disabled='shell_tool apps multi_agent memories plugins image_generation view_image computer_use browser_use in_app_browser code_mode_host shell_snapshot tool_suggest sleep_tool mcp_connection_sharing remote_plugin plugin_sharing browser_use_external multi_agent_v2 skill_mcp_dependency_install hooks'.split()
    cmd=[cli,'exec','--ephemeral','--ignore-user-config','--skip-git-repo-check',
         '-s','read-only','--json','-m','gpt-6-luna']
    for v in ['forced_login_method="chatgpt"','web_search="disabled"','model_reasoning_effort="low"',
              'approval_policy="never"','mcp_servers={}','features.skip_host_skill_discovery=true']+[
              'features.'+x+'=false' for x in disabled]:
        cmd+=['-c',v]
    allowed_env = {'PATH', 'HOME', 'USER', 'LOGNAME', 'SHELL', 'TMPDIR', 'LANG',
                   'LC_ALL', 'CODEX_HOME', 'SSL_CERT_FILE', 'SSL_CERT_DIR',
                   'HTTP_PROXY', 'HTTPS_PROXY', 'NO_PROXY'}
    env = {key:value for key,value in os.environ.items() if key in allowed_env}
    with tempfile.TemporaryDirectory(prefix='ds50-') as td:
        r=subprocess.run(cmd+['-'],input=prompt.encode(),capture_output=True,env=env,cwd=td,timeout=850)
    messages=[];usage={};models=set();errors=[]
    for line in r.stdout.splitlines():
        try:
            z=json.loads(line)
        except ValueError:
            continue
        t=z.get('type')
        if z.get('model'):
            models.add(z['model'])
        if t=='thread.compacted' or (models-{'gpt-6-luna'}):
            raise RuntimeError('检测到上下文压缩或模型切换，未计入')
        if t in ('item.started','item.completed'):
            q=z['item']
            if q['type'] not in ('agent_message','plan','reasoning','error'):
                raise RuntimeError('检测到工具调用，已停止')
            if q['type']=='agent_message' and t=='item.completed':
                messages.append(q['text'])
        if t=='turn.completed':
            usage=z.get('usage') or {}
        if t in ('error','turn.failed'):
            errors.append(str(z.get('message') or z.get('error')))
    if r.returncode or not usage or not messages:
        msg=(str(errors)+r.stderr.decode(errors='ignore')).lower()
        kinds=[k for k in ('login','usage limit','rate limit','context length','not supported','invalid prompt','unauthorized','configuration','disconnected','quota','timeout')if k in msg]
        raise RuntimeError(f'Codex CLI exit {r.returncode} {kinds}，未产生完整回答')
    return messages[-1],dict(requested='gpt-6-luna',reported=sorted(models),attempts=1,
                              tokens=usage.get('input_tokens',0)+usage.get('output_tokens',0),
                              input_tokens=usage.get('input_tokens'),output_tokens=usage.get('output_tokens'))

def numeric_answer(content, task):
    """Retry a missing numeric answer. An incorrect number is a scored choice."""
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError('duplicate key')
        return dict(pairs)
    try:
        result = json.loads(content, object_pairs_hook=unique)
    except (ValueError, TypeError):
        return False
    field = 'anchor_step' if task == 'top1' else 'anchor_steps'
    if type(result) != dict or set(result) != {field}:
        return False
    value = result[field]
    if task == 'top1':
        return type(value) == int
    return type(value) == list and any(type(step) == int for step in value[:3])


def run(args):
    rows=data(args.view)
    task_name=args.task
    modes=['glm','luna'] if args.model=='both' else [args.model]
    prefix=args.prompt.read_text(encoding='utf-8-sig')+'\n===== BENCHMARK CONTRACT =====\n' if args.prompt else ''
    hashes=[sha(compose(row,prefix,args.view,task_name).encode())for row in rows]
    contract=dict(version='anchor-independent-v2',task=task_name,view=args.view,models=modes,prompts=hashes,
                  glm={m:{**PARAMS,'model':GLM_MODELS[m]} for m in modes if m in GLM_MODELS},
                  luna={'model':'gpt-6-luna','effort':'low'},format_attempts=6,
                  rule='independent prompts, independent predictions, fixed denominator of 50')
    out=args.out
    order=sorted(range(len(rows)),key=lambda i:len(rows[i]['messages']))
    order=[order[0],order[-1]]+[i for i in range(len(rows)) if i not in (order[0],order[-1])]
    jobs=[(m,i,out/'cache'/m/(rows[i]['id']+'.json')) for i in order for m in modes]
    with exclusive(out):
        pin=out/'config.json'
        if pin.exists() and read(pin)!=contract:
            raise ValueError('配置或输入与已有断点不同，请更换 --out')
        if not pin.exists():
            write(pin,encode(contract))
        subset=jobs[:len(modes)] if args.pilot else jobs
        todo=[j for j in subset if not j[2].exists()]
        key=None
        if any(j[0] in GLM_MODELS for j in todo):
            key=os.environ.get('GLM_API_KEY')
            if not key and sys.stdin.isatty():
                key=getpass.getpass('GLM_API_KEY (hidden): ').strip()
            if not key:
                raise ValueError('请设置 GLM_API_KEY')
        def one(job):
            m,i,path=job
            if (out/'STOP').exists():
                raise RuntimeError('STOP，断点已保留')
            row=rows[i]
            prompt=compose(row,prefix,args.view,task_name)
            if sha(prompt.encode())!=hashes[i]:
                raise RuntimeError('输入在运行中发生变化')
            t=time.time()
            receipts=[]
            for _ in range(6):
                if (out/'STOP').exists():
                    raise RuntimeError('STOP, cached predictions are preserved')
                content,u=glm(prompt,key,GLM_MODELS[m]) if m in GLM_MODELS else luna(prompt)
                receipts.append(dict(sha256=sha(content.encode()),usage=u))
                if numeric_answer(content,task_name):
                    break
            else:
                raise RuntimeError(f'{row["id"]} returned no parseable {task_name} answer after six attempts')
            pred,status=(parse_one if task_name=="top1" else parse)(content,row)
            raw_steps=None
            if status=='invalid_steps':
                a=json.loads(content)['anchor_steps']
                if isinstance(a,list) and len(a)<=12 and all(type(k)==int and -9999<=k<=9999 for k in a):
                    raw_steps=a
            write(path,encode(dict(invalid_choices=raw_steps,prompt_sha256=hashes[i],prediction=pred,usage=u,
                                    status=status,started=t,ended=time.time(),response_sha256=sha(content.encode()),
                                    attempts=receipts)))
            return m,i,status,u['tokens']
        print(f'{len(subset)} 个位置，待请求 {len(todo)} 个',flush=True)
        with ThreadPoolExecutor(args.workers) as pool:
            futures=[pool.submit(one,j) for j in todo]
            try:
                for n,f in enumerate(as_completed(futures),len(subset)-len(todo)+1):
                    m,i,status,tokens=f.result()
                    print(f'[{n}/{len(subset)}] {m} #{i+1:02} {status} tokens={tokens}',flush=True)
            finally:
                for f in futures:
                    f.cancel()
        if args.pilot:
            return {}
        result={}
        for m in modes:
            batch=[]
            for i,row in enumerate(rows):
                z=read(out/'cache'/m/(row['id']+'.json'))
                if z['prompt_sha256']!=hashes[i] or z['prediction']['id']!=row['id']:
                    raise ValueError('断点与当前输入不符')
                batch.append(encode(z['prediction'])+'\n')
            result[m]=out/(m+'.jsonl')
            write(result[m],''.join(batch))
        write(out/'seal.json',encode({m:sha(p.read_bytes())for m,p in result.items()}))
        return result

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--task',choices=('top1','top3'),required=True)
    p.add_argument('--model',choices=('flash','glm','luna','both'),default='flash')
    p.add_argument('--view',choices=('errors','trace','all'),default='trace')
    p.add_argument('--prompt',type=Path)
    p.add_argument('--pilot',action='store_true')
    p.add_argument('--workers',type=int,choices=range(1,9),default=2)
    p.add_argument('--out',type=Path,default=ROOT/'runs/live')
    run(p.parse_args())
