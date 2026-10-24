# -*- coding: utf-8 -*-
"""A11 DFlash n4 stress benchmark for Q3/Q4 UD targets in fit mode."""
import gzip, json, subprocess, time, urllib.request
from pathlib import Path

ROOT=Path(r"D:\!Projects\benchmark-models")
SCRIPT=ROOT/'scripts'; MODEL_DIR=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF")
SERVER=Path(r"D:\AI\runtimes\src-llama\build-cu12-e1\bin\llama-server.exe")
DRAFT=MODEL_DIR/'Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf'
PORT=8110; CTX=262144; BASE=f'http://127.0.0.1:{PORT}'
TARGETS=[65536,131072,196608,245000]; PICKS=[0,1,2,5,10,20,30,40,50,100]


def gpu():
    return subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.total,clocks.current.graphics','--format=csv,noheader'],text=True).strip()
def kill_port():
    try: out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore')
    except Exception: return
    for line in out.splitlines():
        if f':{PORT} ' in line and 'LISTENING' in line:
            subprocess.run(['taskkill','/F','/PID',line.split()[-1]],capture_output=True)
    time.sleep(4)
def health(timeout=300):
    end=time.time()+timeout
    while time.time()<end:
        try:
            with urllib.request.urlopen(BASE+'/health',timeout=3) as r:
                if json.load(r).get('status')=='ok': return True
        except Exception: time.sleep(3)
    return False
def post(messages,max_tokens=120,timeout=1800):
    body={'model':'local','messages':messages,'max_tokens':max_tokens,'temperature':0,'chat_template_kwargs':{'enable_thinking':False}}
    req=urllib.request.Request(BASE+'/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json'})
    t=time.time()
    with urllib.request.urlopen(req,timeout=timeout) as r: d=json.load(r)
    d['_wall_s']=round(time.time()-t,2); return d
def text(d): return ((d.get('choices') or [{}])[0].get('message') or {}).get('content','').strip()
def usage(d):
    u=d.get('usage') or {}
    return {'prompt_tokens':u.get('prompt_tokens'),'completion_tokens':u.get('completion_tokens'),'wall_s':d.get('_wall_s'),'timings':d.get('timings')}
def corpus(target):
    rows=[]
    # Calibrated against the verified A11 run: ~50 records per token target.
    for i in range(max(1,target//50)):
        rows.append(f'telemetry record={i:06d} host=node-{i%97:02d} cpu={31+i%61} mem={12000+i%7000}MB net_in={i%997}MB/s net_out={(i*7)%991}MB/s status={"OK" if i%13 else "DEGRADED"} region={"eu" if i%2 else "us"}.')
    return '\n'.join(rows)
def run_niah():
    out=[]
    for target in TARGETS:
        code=f'CODE-{target}'; arch=corpus(target)
        needle=f'\nNEEDLE target={target} code={code} owner=Ksenia checksum={target+314}.\n'
        arch=arch[:len(arch)//2]+needle+arch[len(arch)//2:]
        try:
            d=post([{'role':'system','content':'Retrieve exact facts from this archive only.\n\n'+arch},{'role':'user','content':f'What are code, owner, checksum for target={target}?'}],80)
            ans=text(d); u=usage(d); row={'target':target,'actual_prompt_tokens':u['prompt_tokens'],'completion_tokens':u['completion_tokens'],'wall_s':u['wall_s'],'answer':ans,'pass':code in ans and str(target+314) in ans,'vram':gpu()}
        except Exception as e: row={'target':target,'error':repr(e),'vram':gpu()}
        out.append(row); print('NIAH',row,flush=True)
    return out
def fetch_he():
    p=SCRIPT/'HumanEval.jsonl'
    if not p.exists():
        with urllib.request.urlopen('https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz',timeout=60) as r: p.write_bytes(gzip.decompress(r.read()))
    return p
def run_he():
    rows=[json.loads(x) for x in fetch_he().read_text(encoding='utf-8').splitlines() if x.strip()]; out=[]
    for i in PICKS:
        row=rows[i]; d=None; ans=''
        try:
            d=post([{'role':'system','content':'Complete the Python function. Output ONLY valid Python code. Include required imports, no markdown.'},{'role':'user','content':row['prompt']}],300,300)
            ans=text(d).replace('```python','').replace('```','').strip(); ns={}; exec('from typing import *\n'+ans,ns,ns); exec(row['test'],ns,ns); ok=True; err=''
        except Exception as e: ok=False; err=repr(e)
        item={'task_id':row['task_id'],'pass':ok,'error':err,'usage':usage(d) if d else None,'answer':ans[:1000]}; out.append(item); print('HE',item,flush=True)
    return out
def run_agentic():
    out=[]
    tools=[{'type':'function','function':{'name':'deploy_service','description':'Deploy a service','parameters':{'type':'object','properties':{'service':{'type':'string'},'env':{'type':'string'},'port':{'type':'integer'},'ssl':{'type':'boolean'}},'required':['service','env','port','ssl']}}}]
    try:
        d=post([{'role':'system','content':'You must call the provided tool and fill every required field.'},{'role':'user','content':'Deploy nginx to staging on port 8080 with SSL enabled.'}],150); m=(d.get('choices') or [{}])[0].get('message') or {}; tc=m.get('tool_calls') or []; args=json.loads(tc[0]['function']['arguments']) if tc else {}; out.append({'name':'multi_param_tool','pass':bool(tc and args=={'service':'nginx','env':'staging','port':8080,'ssl':True}),'result':args,'usage':usage(d)})
    except Exception as e: out.append({'name':'multi_param_tool','pass':False,'error':repr(e)})
    try:
        d=post([{'role':'system','content':'Output ONLY a search/replace block exactly:\n<<<<<<< SEARCH\nold\n=======\nnew\n>>>>>>> REPLACE'},{'role':'user','content':'Refactor this code to multiply instead of add:\ndef calc(a, b):\n    result = a + b\n    return result'}],150); a=text(d); out.append({'name':'diff_patch','pass':'<<<<<<< SEARCH' in a and '>>>>>>> REPLACE' in a and 'result = a * b' in a,'result':a,'usage':usage(d)})
    except Exception as e: out.append({'name':'diff_patch','pass':False,'error':repr(e)})
    try:
        d=post([{'role':'system','content':'Output strictly raw JSON, no markdown.'},{'role':'user','content':"Return keys status='ok' and count=42."}],80); a=text(d); obj=json.loads(a); out.append({'name':'strict_json','pass':obj.get('status')=='ok' and obj.get('count')==42,'result':a,'usage':usage(d)})
    except Exception as e: out.append({'name':'strict_json','pass':False,'error':repr(e)})
    print('AGENTIC',out,flush=True); return out
def main():
    quant=__import__('sys').argv[1].upper(); assert quant in ('Q3','Q4')
    model=MODEL_DIR/f'Qwen3.6-35B-A3B-MTP-UD-{quant}_K_XL.gguf'
    if not model.exists() or not DRAFT.exists() or not SERVER.exists(): raise SystemExit(f'missing: {model} / {DRAFT} / {SERVER}')
    subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800']); kill_port()
    log=SCRIPT/f'a11_dflash_{quant.lower()}_server.log'; lf=open(log,'w',encoding='utf-8')
    args=[str(SERVER),'-m',str(model),'--model-draft',str(DRAFT),'--spec-type','draft-dflash','--spec-draft-n-min','1','--spec-draft-n-max','4','--spec-draft-ngl','all','--alias','local','--fit','on','--fit-ctx',str(CTX),'-c',str(CTX),'-np','1','-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','--host','127.0.0.1','--port',str(PORT)]
    proc=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT)
    if not health(): proc.kill(); raise SystemExit('server failed to start')
    result={'config':{'quant':quant,'model':str(model),'draft':str(DRAFT),'runtime':'458681e','ctx':CTX,'np':1,'kv':'q4_0','fit':True,'dflash_nmax':4,'clock':'2800'},'startup_vram':gpu(),'niah':run_niah(),'humaneval':run_he(),'agentic':run_agentic(),'final_vram':gpu(),'server_log':str(log)}
    out=SCRIPT/f'a11_dflash_{quant.lower()}_results.json'; out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    report=ROOT/f'docs/RESULTS/2026-09-14_a11-dflash-{quant.lower()}-stress.md'; lines=[f'# A11 DFlash n4 — Qwen3.6 UD-{quant}_K_XL\n',f'Runtime `458681e`, CUDA 12.8, `--fit on --fit-ctx {CTX}`, `-np 1`, q4_0 KV, locked 2800 MHz.\n','## NIAH\n']
    for x in result['niah']: lines.append(f"- target={x['target']}: actual={x.get('actual_prompt_tokens')}, pass={x.get('pass')}, wall={x.get('wall_s')}s, answer={x.get('answer','')[:160]!r}")
    h=result['humaneval']; lines += [f'\n## HumanEval canonical subset\n**{sum(x.get("pass",False) for x in h)}/{len(h)}** passed.\n']+[f"- {x['task_id']}: {x['pass']} {x['error']}" for x in h]
    a=result['agentic']; lines += [f'\n## Agentic stress\n**{sum(x.get("pass",False) for x in a)}/{len(a)}** passed.\n']+[f"- {x['name']}: {x['pass']} {x.get('error','')}" for x in a]
    lines.append(f'\nАртефакты: `{out}`, `{log}`, `{Path(__file__).name}`.\n'); report.write_text('\n'.join(lines),encoding='utf-8')
    try: proc.terminate(); proc.wait(timeout=10)
    except Exception: proc.kill()
    lf.close(); print('DONE',out,report,flush=True)
if __name__=='__main__': main()
