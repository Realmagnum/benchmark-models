# -*- coding: utf-8 -*-
"""B18: ik_llama old/new A/B with defer-ple and CUDA graphs on native IQ4_KS."""
import json, os, subprocess, sys, time, urllib.request
ROOT=r"D:\!Projects\benchmark-models"
MODEL=r"D:/AI/models/hf/cHunter789/Qwen3.8-27B-i1-IQ4_KS_KT-GGUF/Qwen3.8-27B.i1-IQ4_KT-attn_qkv-IQ4_KS.gguf"
PORT=8110; CTX=65536; NREP=4
OLD=r"D:\AI\runtimes\benchmark-models\runtime-ik\build-cu12\bin\Release\llama-server.exe"
NEW=r"D:\AI\runtimes\benchmark-models\runtime-ik-fresh\build-cu12\bin\Release\llama-server.exe"
PROMPTS=["Write a Python function to compute Fibonacci numbers and explain it.\n","Explain TCP three-way handshake.\n","Write a Python regex for IPv4 validation.\n","Explain Python dictionaries and their complexity.\n"]

def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore');pids=set()
 for l in out.splitlines():
  if ':%d '%PORT in l and 'LISTENING' in l:pids.add(l.split()[-1])
 for pid in pids:subprocess.run(['taskkill','/F','/PID',pid],capture_output=True)
 time.sleep(4)
def health(timeout=240):
 t=time.time()
 while time.time()-t<timeout:
  try:
   with urllib.request.urlopen('http://127.0.0.1:%d/health'%PORT,timeout=3) as r:
    if json.load(r).get('status')=='ok':return True
  except Exception:pass
  time.sleep(3)
 return False
def gen(prompt):
 body=json.dumps({'prompt':prompt,'n_predict':200,'temperature':0,'seed':7,'cache_prompt':False}).encode()
 req=urllib.request.Request('http://127.0.0.1:%d/completion'%PORT,body,{'Content-Type':'application/json'});t=time.time()
 with urllib.request.urlopen(req,timeout=300) as r:o=json.load(r)
 tm=o.get('timings',{});return tm.get('predicted_per_second'),tm.get('predicted_n'),time.time()-t

env=dict(os.environ);env['PATH']=r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;'+env.get('PATH','')
results=[]
for name,server in [('old',OLD),('new',NEW)]:
 for defer in [False,True]:
  kill();args=[server,'-m',MODEL,'--alias','local','-ngl','999','-c',str(CTX),'-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','-np','1','--host','127.0.0.1','--port',str(PORT)]
  if defer:args += ['--defer-ple']
  tag='%s_%s'% (name,'defer' if defer else 'nodefer');log=os.path.join(ROOT,'scripts','b18_%s.log'%tag);lf=open(log,'w',encoding='utf-8');p=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT,env=env)
  if not health():results.append({'tag':tag,'error':'start_failed'});p.kill();lf.close();continue
  vram=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader'],text=True).strip();vals=[]
  for i in range(NREP):
   try: vals.append(gen(PROMPTS[i%len(PROMPTS)]));print(tag,i+1,vals[-1],flush=True)
   except Exception as e: print(tag,'ERROR',type(e).__name__,flush=True)
   time.sleep(1)
  row={'tag':tag,'vram':vram,'runs':vals,'mean':round(sum(x[0] for x in vals)/len(vals),2) if vals else None};results.append(row);print('RESULT',row,flush=True)
  try:p.terminate();time.sleep(3);p.kill()
  except Exception:pass
  lf.close()
with open(os.path.join(ROOT,'scripts','b18_results.jsonl'),'w',encoding='utf-8') as f:
 for r in results:f.write(json.dumps(r,ensure_ascii=False)+'\n')
print('DONE',flush=True)
