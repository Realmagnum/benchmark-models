# -*- coding: utf-8 -*-
"""A10: fair sweep baseline vs MTP vs DFlash on Qwen3.6-35B-A3B."""
import json, os, subprocess, sys, time, urllib.request
ROOT=r"D:\!Projects\benchmark-models"
SERVER=r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin\llama-server.exe"
MDIR=r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF"
MODEL=MDIR+"/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
MTP=MDIR+"/Qwen3.6-35B-A3B-MTP-UD-Q3_K_XL.gguf"
DFLASH=MDIR+"/Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf"
PORT=8110; CTX=int(sys.argv[1]) if len(sys.argv)>1 else 65536; NREP=int(sys.argv[2]) if len(sys.argv)>2 else 4
CONFIGS=[('baseline',None,None),('mtp_n3',MTP,'draft-mtp'),('dflash_n4',DFLASH,'draft-dflash'),('dflash_n8',DFLASH,'draft-dflash'),('dflash_n15',DFLASH,'draft-dflash')]
PROMPTS=["Write a Python function to compute the nth Fibonacci number and explain it.\n","Explain in detail how TCP three-way handshake works.\n","Write a regex to validate IPv4 addresses in Python.\n","Describe the main data structures in Python and their use cases.\n"]

def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore'); pids=set()
 for line in out.splitlines():
  if ':%d '%PORT in line and 'LISTENING' in line:pids.add(line.split()[-1])
 for pid in pids: subprocess.run(['taskkill','/F','/PID',pid],capture_output=True)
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
 req=urllib.request.Request('http://127.0.0.1:%d/completion'%PORT,body,{'Content-Type':'application/json'})
 t=time.time()
 with urllib.request.urlopen(req,timeout=300) as r:o=json.load(r)
 tm=o.get('timings',{});return {'pps':tm.get('predicted_per_second'),'n':tm.get('predicted_n'),'wall':time.time()-t}
env=dict(os.environ);env['PATH']=r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;'+env.get('PATH','')
results=[]
for name,draft,stype in CONFIGS:
 kill();args=[SERVER,'-m',MODEL,'--alias','local','-ngl','999','-c',str(CTX),'-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','-np','1','--host','127.0.0.1','--port',str(PORT)]
 if draft:
  nmax={'mtp_n3':3,'dflash_n4':4,'dflash_n8':8,'dflash_n15':15}[name]
  args += ['--model-draft',draft,'--spec-type',stype,'--spec-draft-n-min','1','--spec-draft-n-max',str(nmax),'--spec-draft-ngl','all']
 log=os.path.join(ROOT,'scripts','a10_%s_%dk.log'%(name,CTX//1024));lf=open(log,'w',encoding='utf-8');p=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT,env=env)
 if not health():
  results.append({'config':name,'error':'start_failed'});p.kill();lf.close();continue
 vram=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader'],text=True).strip();vals=[];errs=[]
 for i in range(NREP):
  try: vals.append(gen(PROMPTS[i%len(PROMPTS)]));print(name,i+1,vals[-1],flush=True)
  except Exception as e:errs.append(type(e).__name__);print(name,'ERROR',type(e).__name__,flush=True)
  time.sleep(1)
 row={'config':name,'ctx':CTX,'vram':vram,'runs':vals,'errors':errs,'pps_mean':round(sum(x['pps'] for x in vals)/len(vals),2) if vals else None};results.append(row);print('RESULT',row,flush=True)
 try:p.terminate();time.sleep(3);p.kill()
 except Exception:pass
 lf.close()
with open(os.path.join(ROOT,'scripts','a10_sweep_results.jsonl'),'w',encoding='utf-8') as f:
 for r in results:f.write(json.dumps(r,ensure_ascii=False)+'\n')
print('DONE',flush=True)
