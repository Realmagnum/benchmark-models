# -*- coding: utf-8 -*-
"""A10: DFlash n4 at 262k, six sequential requests for stability/speed."""
import json, os, subprocess, sys, time, urllib.request, socket
ROOT=r"D:\!Projects\benchmark-models"
SERVER=r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin\llama-server.exe"
M=r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF"
MODEL=M+"/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"; DRAFT=M+"/Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf"
PORT=8110
prompts=["Write a Python function to compute the nth Fibonacci number and explain it.\n","Explain in detail how TCP three-way handshake works.\n","Write a regex to validate IPv4 addresses in Python.\n","Describe the main data structures in Python and their use cases.\n","Write a function to reverse a linked list in place.\n","Explain what a semaphore is and give a code example.\n"]
outlog=os.path.join(ROOT,"scripts","a10_dflash_n4_262k.log")
def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore');pids=set()
 for line in out.splitlines():
  if ':%d '%PORT in line and 'LISTENING' in line:pids.add(line.split()[-1])
 for pid in pids:subprocess.run(['taskkill','/F','/PID',pid],capture_output=True)
 time.sleep(4)
def health():
 t=time.time()
 while time.time()-t<300:
  try:
   with urllib.request.urlopen('http://127.0.0.1:%d/health'%PORT,timeout=3) as r:
    if json.load(r).get('status')=='ok':return True
  except Exception:pass
  time.sleep(3)
 return False
def gen(p):
 body=json.dumps({'prompt':p,'n_predict':200,'temperature':0,'seed':7,'cache_prompt':False}).encode()
 req=urllib.request.Request('http://127.0.0.1:%d/completion'%PORT,body,{'Content-Type':'application/json'});t=time.time()
 with urllib.request.urlopen(req,timeout=600) as r:o=json.load(r)
 tm=o.get('timings',{});return tm.get('predicted_per_second'),tm.get('predicted_n'),time.time()-t
env=dict(os.environ);env['PATH']=r'C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;'+env.get('PATH','')
kill();args=[SERVER,'-m',MODEL,'--model-draft',DRAFT,'--spec-type','draft-dflash','--spec-draft-n-min','1','--spec-draft-n-max','4','--spec-draft-ngl','all','--alias','local','-ngl','999','-c','262144','-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','-np','1','--host','127.0.0.1','--port',str(PORT)]
lf=open(outlog,'w',encoding='utf-8');p=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT,env=env)
if not health():print('START FAILED');p.kill();sys.exit(1)
print('started vram',subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader'],text=True).strip(),flush=True)
vals=[]
for i,x in enumerate(prompts):
 try:
  pps,n,wall=gen(x);vals.append(pps);print('gen%d pps=%.2f n=%s wall=%.1f'%(i+1,pps,n,wall),flush=True)
 except Exception as e:print('gen%d ERROR %s'%(i+1,type(e).__name__),flush=True)
 time.sleep(1)
print('mean',round(sum(vals)/len(vals),2) if vals else None, 'vals',vals,flush=True)
try:p.terminate();time.sleep(3);p.kill()
except Exception:pass
lf.close()
