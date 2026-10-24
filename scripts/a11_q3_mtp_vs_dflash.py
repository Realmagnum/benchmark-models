# -*- coding: utf-8 -*-
"""A11 fair Q3 A/B: native MTP n3 vs DFlash n4, identical target/workload."""
import gzip,json,subprocess,time,urllib.request,os
from pathlib import Path
ROOT=Path(r"D:\!Projects\benchmark-models"); S=ROOT/'scripts'; MD=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF")
SERVER=Path(r"D:\AI\runtimes\src-llama\build-cu12-e1\bin\llama-server.exe"); PORT=8110; CTX=262144; BASE=f'http://127.0.0.1:{PORT}'
TARGET=MD/'Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf'; DFLASH=MD/'Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf'
TARGETS=[65536,131072,196608,245000]; PICKS=[0,1,2,5,10,20,30,40,50,100]
PROMPTS=['Write a Python function to compute the nth Fibonacci number and explain it.','Explain in detail how TCP three-way handshake works.','Write a regex to validate IPv4 addresses in Python.','Describe the main data structures in Python and their use cases.']
def gpu(): return subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.total,clocks.current.graphics','--format=csv,noheader'],text=True).strip()
def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore')
 for x in out.splitlines():
  if f':{PORT} ' in x and 'LISTENING' in x: subprocess.run(['taskkill','/F','/PID',x.split()[-1]],capture_output=True)
 time.sleep(4)
def health():
 for _ in range(100):
  try:
   with urllib.request.urlopen(BASE+'/health',timeout=3) as r:
    if json.load(r).get('status')=='ok': return True
  except Exception: pass
  time.sleep(3)
 return False
def post(msg,max_tokens=120,timeout=1800):
 b=json.dumps({'model':'local','messages':msg,'max_tokens':max_tokens,'temperature':0,'seed':7,'chat_template_kwargs':{'enable_thinking':False}}).encode(); t=time.time()
 with urllib.request.urlopen(urllib.request.Request(BASE+'/v1/chat/completions',b,{'Content-Type':'application/json'}),timeout=timeout) as r: d=json.load(r)
 d['_wall_s']=round(time.time()-t,2); return d
def tx(d): return ((d.get('choices') or [{}])[0].get('message') or {}).get('content','').strip()
def us(d):
 u=d.get('usage') or {}; z=d.get('timings') or {}; return {'prompt_tokens':u.get('prompt_tokens'),'completion_tokens':u.get('completion_tokens'),'wall_s':d['_wall_s'],'prompt_tps':z.get('prompt_per_second'),'tg_tps':z.get('predicted_per_second'),'draft_n':z.get('draft_n'),'accepted_n':z.get('draft_n_accepted'),'acceptance':round(z.get('draft_n_accepted',0)/z['draft_n'],4) if z.get('draft_n') else None}
def archive(n): return '\n'.join(f'telemetry record={i:06d} host=node-{i%97:02d} cpu={31+i%61} mem={12000+i%7000}MB net={i%997} status=OK.' for i in range(max(1,n//50)))
def niah():
 o=[]
 for n in TARGETS:
  code=f'CODE-{n}'; a=archive(n); needle=f'\nNEEDLE target={n} code={code} owner=Ksenia checksum={n+314}.\n'; a=a[:len(a)//2]+needle+a[len(a)//2:]
  try:
   d=post([{'role':'system','content':'Retrieve exact facts from this archive only.\n\n'+a},{'role':'user','content':f'What are code, owner, checksum for target={n}?'}],80); x=us(d); x.update(target=n,answer=tx(d),passed=code in tx(d) and str(n+314) in tx(d),vram=gpu())
  except Exception as e: x={'target':n,'error':repr(e),'vram':gpu()}
  o.append(x); print('NIAH',x,flush=True)
 return o
def speed():
 o=[]
 for p in PROMPTS:
  d=post([{'role':'user','content':p}],200,300); x=us(d); x['prompt']=p; o.append(x); print('SPEED',x,flush=True)
 return o
def he():
 p=S/'HumanEval.jsonl'
 if not p.exists():
  with urllib.request.urlopen('https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz',timeout=60) as r:p.write_bytes(gzip.decompress(r.read()))
 rows=[json.loads(x) for x in p.read_text(encoding='utf8').splitlines() if x.strip()]; o=[]
 for i in PICKS:
  r=rows[i]; d=None; ans=''
  try:
   d=post([{'role':'system','content':'Complete the Python function. Output ONLY valid Python code. Include required imports, no markdown.'},{'role':'user','content':r['prompt']}],300,300); ans=tx(d).replace('```python','').replace('```','').strip(); ns={}; exec('from typing import *\n'+ans,ns,ns); exec(r['test'],ns,ns); ok=True; err=''
  except Exception as e: ok=False; err=repr(e)
  x={'task_id':r['task_id'],'pass':ok,'error':err,'usage':us(d) if d else None,'answer':ans[:1000]};o.append(x);print('HE',x,flush=True)
 return o
def agentic():
 o=[]
 tests=[('multi_param_tool','You must call the provided tool and fill every required field.','Deploy nginx to staging on port 8080 with SSL enabled.',150),('diff_patch','Output ONLY a search/replace block exactly:\n<<<<<<< SEARCH\nold\n=======\nnew\n>>>>>>> REPLACE','Refactor this code to multiply instead of add:\ndef calc(a, b):\n    result = a + b\n    return result',150),('strict_json','Output strictly raw JSON, no markdown.',"Return keys status='ok' and count=42.",80)]
 for name,sy,pr,mx in tests:
  try:
   d=post([{'role':'system','content':sy},{'role':'user','content':pr}],mx); a=tx(d); m=(d.get('choices')or[{}])[0].get('message')or{}; tc=m.get('tool_calls')or[]
   if name=='multi_param_tool': val=json.loads(tc[0]['function']['arguments']) if tc else {}; ok=bool(tc and val=={'service':'nginx','env':'staging','port':8080,'ssl':True})
   elif name=='diff_patch':val=a;ok='<<<<<<< SEARCH' in a and '>>>>>>> REPLACE' in a and 'result = a * b' in a
   else:val=a; q=json.loads(a);ok=q.get('status')=='ok' and q.get('count')==42
   x={'name':name,'pass':ok,'result':val,'usage':us(d)}
  except Exception as e:x={'name':name,'pass':False,'error':repr(e)}
  o.append(x);print('AGENT',x,flush=True)
 return o
def run(name,draft,typ,nmax):
 kill(); log=S/f'a11_q3_{name}_server.log'; f=open(log,'w',encoding='utf8'); args=[str(SERVER),'-m',str(TARGET),'--model-draft',str(draft),'--spec-type',typ,'--spec-draft-n-min','1','--spec-draft-n-max',str(nmax),'--spec-draft-ngl','all','--alias','local','--fit','on','--fit-ctx',str(CTX),'-c',str(CTX),'-np','1','-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','--jinja','--host','127.0.0.1','--port',str(PORT)]
 p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT,env=dict(os.environ,PATH=r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;'+os.environ['PATH']))
 if not health(): p.kill();f.close();raise RuntimeError('server failed')
 r={'config':{'name':name,'target':str(TARGET),'draft':str(draft),'spec_type':typ,'nmax':nmax,'runtime':'458681e','cuda':'12.8','fit_ctx':CTX,'np':1,'kv':'q4_0','clock_lock_mhz':2800},'startup_vram':gpu(),'speed':speed(),'niah':niah(),'humaneval':he(),'agentic':agentic(),'final_vram':gpu(),'server_log':str(log)}
 (S/f'a11_q3_{name}_results.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8'); p.terminate()
 try:p.wait(15)
 except: p.kill()
 f.close();return r
def main():
 if not all(x.exists() for x in [TARGET,DFLASH,SERVER]):raise SystemExit('required model/runtime missing')
 subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800'],check=True)
 allr={'methodology':'Same target Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL; same CUDA 12.8, 2800MHz lock, q4_0 KV, np=1, fit 262144, test sequence and seed. MTP draft uses the native MTP GGUF itself; DFlash uses williamliao Q8 draft.','mtp_n3':run('mtp_n3',TARGET,'draft-mtp',3),'dflash_n4':run('dflash_n4',DFLASH,'draft-dflash',4)}
 def avg(a,k):
  v=[x['usage'][k] for x in a['humaneval']+a['agentic'] if x.get('usage') and x['usage'].get(k)!=None];return round(sum(v)/len(v),2) if v else None
 summary={n:{'speed_tg_mean':round(sum(x['tg_tps'] for x in r['speed'])/len(r['speed']),2),'speed_acceptance_mean':round(sum(x['acceptance'] for x in r['speed'])/len(r['speed']),4),'prefill_tps_at_245k':r['niah'][-1].get('prompt_tps'),'niah_pass':f"{sum(x.get('passed',False) for x in r['niah'])}/4",'humaneval_pass':f"{sum(x['pass'] for x in r['humaneval'])}/10",'agentic_pass':f"{sum(x['pass'] for x in r['agentic'])}/3",'human_agent_tg_mean':avg(r,'tg_tps'),'human_agent_acceptance_mean':avg(r,'acceptance')} for n,r in allr.items()}
 allr['summary']=summary; (S/'a11_q3_mtp_vs_dflash_results.json').write_text(json.dumps(allr,ensure_ascii=False,indent=2),encoding='utf8')
 lines=['# A11 — Qwen3.6 UD-Q3_K_XL: MTP n3 vs DFlash n4','','## Methodology',allr['methodology'],'','## Summary','| Metric | MTP n3 | DFlash n4 |','|---|---:|---:|']
 for k in summary['mtp_n3']:lines.append(f'| {k} | {summary["mtp_n3"][k]} | {summary["dflash_n4"][k]} |')
 lines+=['','Artifacts: `scripts/a11_q3_mtp_vs_dflash_results.json`, per-mode JSON, per-mode server logs, and this runner.']
 (ROOT/'docs/RESULTS/2026-09-17_a11-q3-mtp-vs-dflash.md').write_text('\n'.join(lines),encoding='utf8');print('DONE',json.dumps(summary),flush=True)
if __name__=='__main__':main()
