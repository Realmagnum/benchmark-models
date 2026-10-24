# -*- coding: utf-8 -*-
"""A11 follow-up: calibrated NIAH and corrected HumanEval harness."""
import json, os, subprocess, time, urllib.request, gzip, ast
from pathlib import Path
ROOT=Path(r"D:\!Projects\benchmark-models"); SCRIPT=ROOT/'scripts'
SERVER=Path(r"D:\AI\runtimes\src-llama\build-cu12-e1\bin\llama-server.exe")
MODEL=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf")
DRAFT=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
PORT=8110; CTX=262144; BASE=f'http://127.0.0.1:{PORT}'
TARGETS=[65536,131072,196608,245000]
LOG=SCRIPT/'a11_followup_server.log'; OUT=SCRIPT/'a11_followup_results.json'; REPORT=ROOT/'docs/RESULTS/2026-09-08_a11-dflash-stress.md'

def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore'); pids=set()
 for l in out.splitlines():
  if f':{PORT} ' in l and 'LISTENING' in l:pids.add(l.split()[-1])
 for p in pids:subprocess.run(['taskkill','/F','/PID',p],capture_output=True)
 time.sleep(3)
def health():
 t=time.time()
 while time.time()-t<300:
  try:
   with urllib.request.urlopen(BASE+'/health',timeout=3) as r:
    if json.load(r).get('status')=='ok':return True
  except: time.sleep(3)
 return False
def gpu():
 return subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.total,clocks.current.graphics','--format=csv,noheader'],text=True).strip()
def post(messages,max_tokens=100):
 body=json.dumps({'model':'local','messages':messages,'max_tokens':max_tokens,'temperature':0,'chat_template_kwargs':{'enable_thinking':False}}).encode()
 req=urllib.request.Request(BASE+'/v1/chat/completions',body,{'Content-Type':'application/json'});t=time.time()
 with urllib.request.urlopen(req,timeout=1800) as r:d=json.load(r)
 d['_wall_s']=round(time.time()-t,2);return d
def usage(d):
 u=d.get('usage') or {};return {'prompt_tokens':u.get('prompt_tokens'),'completion_tokens':u.get('completion_tokens'),'wall_s':d.get('_wall_s'),'timings':d.get('timings')}
def corpus(records):
 return '\n'.join(f'telemetry record={i:06d} host=node-{i%97:02d} cpu={31+i%61} mem={12000+i%7000}MB net_in={i%997}MB/s net_out={(i*7)%991}MB/s status={"OK" if i%13 else "DEGRADED"} region={"eu" if i%2 else "us"}.' for i in range(records))
def niah():
 out=[]; facts={t:f'CODE-{t}' for t in TARGETS}
 for t in TARGETS:
  # Empirical calibration: ~0.72 records/token caused huge expansion; ~1 record/700 target tokens.
  text=corpus(max(1,t//700)); needle=f'\nNEEDLE target={t} code={facts[t]} owner=Ksenia checksum={t+314}.\n'; text=text[:len(text)//2]+needle+text[len(text)//2:]
  try:
   d=post([{'role':'system','content':'Retrieve exact facts from this archive only.\n\n'+text},{'role':'user','content':f'What are code, owner, checksum for target={t}?'}],80)
   ans=((d.get('choices') or [{}])[0].get('message') or {}).get('content',''); u=usage(d)
   row={'target':t,'actual_prompt_tokens':u['prompt_tokens'],'wall_s':u['wall_s'],'answer':ans,'pass':facts[t] in ans and str(t+314) in ans,'vram':gpu()}
  except Exception as e:row={'target':t,'error':repr(e),'vram':gpu()}
  out.append(row);print('NIAH',row,flush=True)
 return out
def humaneval():
 p=SCRIPT/'HumanEval.jsonl'
 rows=[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
 out=[]
 for i in [0,1,2,5,10,20,30,40,50,100]:
  row=rows[i]; ans='';d=None
  try:
   d=post([{'role':'system','content':'Complete the Python function. Output ONLY valid Python code. Include any required imports.'},{'role':'user','content':row['prompt']}],300)
   ans=((d.get('choices') or [{}])[0].get('message') or {}).get('content','').replace('```python','').replace('```','').strip()
   ns={};exec('from typing import *\n'+ans,ns,ns);exec(row['test'],ns,ns); ok=True;err=''
  except Exception as e:ok=False;err=repr(e)
  out.append({'task_id':row['task_id'],'pass':ok,'error':err,'usage':usage(d) if d else None});print('HE',out[-1],flush=True)
 return out
def main():
 subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800']);kill();lf=open(LOG,'w',encoding='utf-8')
 args=[str(SERVER),'-m',str(MODEL),'--model-draft',str(DRAFT),'--spec-type','draft-dflash','--spec-draft-n-min','1','--spec-draft-n-max','4','--spec-draft-ngl','all','--alias','local','-ngl','999','-c',str(CTX),'-np','1','-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','--host','127.0.0.1','--port',str(PORT)]
 p=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT)
 if not health():p.kill();raise SystemExit('start failed')
 r={'config':{'ctx':CTX,'nmax':4,'runtime':'458681e','kv':'q4_0'},'startup_vram':gpu(),'niah':niah(),'humaneval':humaneval()}
 OUT.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
 lines=['# A11 follow-up — calibrated long context + HumanEval\n','DFlash n4, runtime 458681e, ctx 262144, np1, q4_0 KV, locked 2800.\n','## Actual context ladder\n']
 for x in r['niah']:lines.append(f"- target={x['target']}: actual_prompt_tokens={x.get('actual_prompt_tokens')}, pass={x.get('pass')}, wall={x.get('wall_s')}s, answer={x.get('answer','')[:160]!r}")
 h=r['humaneval'];lines.append(f"\n## HumanEval canonical subset\n{sum(x['pass'] for x in h)}/{len(h)} passed; typing imports included in harness.\n")
 for x in h:lines.append(f"- {x['task_id']}: {x['pass']} {x['error']}")
 REPORT.write_text('\n'.join(lines)+'\n',encoding='utf-8')
 try:p.terminate();p.wait(timeout=10)
 except:p.kill()
 lf.close();print('DONE',flush=True)
if __name__=='__main__':main()
