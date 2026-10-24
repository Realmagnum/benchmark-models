# -*- coding: utf-8 -*-
import json, subprocess, time, urllib.request
from pathlib import Path
ROOT=Path(r"D:\!Projects\benchmark-models"); SCRIPT=ROOT/'scripts'
SERVER=Path(r"D:\AI\runtimes\src-llama\build-cu12-e1\bin\llama-server.exe")
MODEL=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf")
DRAFT=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
PORT=8110; CTX=262144; BASE=f'http://127.0.0.1:{PORT}'
TARGETS=[65536,131072,196608,245000]

def kill():
 out=subprocess.check_output(['netstat','-ano'],text=True,errors='ignore');pids=set()
 for l in out.splitlines():
  if f':{PORT} ' in l and 'LISTENING' in l:pids.add(l.split()[-1])
 for x in pids:subprocess.run(['taskkill','/F','/PID',x],capture_output=True)
 time.sleep(3)
def health():
 t=time.time()
 while time.time()-t<300:
  try:
   with urllib.request.urlopen(BASE+'/health',timeout=3) as r:
    if json.load(r).get('status')=='ok':return True
  except:time.sleep(3)
 return False
def gpu():return subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.total,clocks.current.graphics','--format=csv,noheader'],text=True).strip()
def post(text):
 body=json.dumps({'model':'local','messages':[{'role':'system','content':'Use only the archive below. Return the exact code, owner and checksum for the target.\n\n'+text},{'role':'user','content':'Find the NEEDLE and return code, owner, checksum.'}],'max_tokens':80,'temperature':0,'chat_template_kwargs':{'enable_thinking':False}}).encode()
 req=urllib.request.Request(BASE+'/v1/chat/completions',body,{'Content-Type':'application/json'});t=time.time()
 with urllib.request.urlopen(req,timeout=1800) as r:d=json.load(r)
 d['_wall_s']=round(time.time()-t,2);return d
def corpus(records):
 rows=[]
 for i in range(records):rows.append(f'telemetry record={i:06d} host=node-{i%97:02d} cpu={31+i%61} mem={12000+i%7000}MB net_in={i%997}MB/s net_out={(i*7)%991}MB/s status={"OK" if i%13 else "DEGRADED"} region={"eu" if i%2 else "us"}.')
 return '\n'.join(rows)

def main():
 subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800']);kill();lf=open(SCRIPT/'a11_niah_real_server.log','w',encoding='utf-8')
 args=[str(SERVER),'-m',str(MODEL),'--model-draft',str(DRAFT),'--spec-type','draft-dflash','--spec-draft-n-min','1','--spec-draft-n-max','4','--spec-draft-ngl','all','--alias','local','-ngl','999','-c',str(CTX),'-np','1','-ctk','q4_0','-ctv','q4_0','-fa','on','-t','12','-b','2048','-ub','512','--host','127.0.0.1','--port',str(PORT)]
 p=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT)
 if not health():raise SystemExit('start failed')
 rows=[]
 for target in TARGETS:
  # empirical calibration from previous raw run: ~50 tokens/record on this tokenizer
  text=corpus(max(1,target//50));code=f'CODE-{target}';needle=f'\nNEEDLE target={target} code={code} owner=Ksenia checksum={target+314}.\n';text=text[:len(text)//2]+needle+text[len(text)//2:]
  try:
   d=post(text);u=d.get('usage') or {};ans=((d.get('choices') or [{}])[0].get('message') or {}).get('content','');row={'target':target,'actual_prompt_tokens':u.get('prompt_tokens'),'completion_tokens':u.get('completion_tokens'),'wall_s':d.get('_wall_s'),'pass':code in ans and str(target+314) in ans,'answer':ans,'vram':gpu()}
  except Exception as e:row={'target':target,'error':repr(e),'vram':gpu()}
  rows.append(row);print(row,flush=True)
 Path(SCRIPT/'a11_niah_real_results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
 try:p.terminate();p.wait(timeout=10)
 except:p.kill()
 lf.close()
 print('DONE')
if __name__=='__main__':main()
