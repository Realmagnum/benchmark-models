import json, os, subprocess, time, urllib.request, threading, csv
from pathlib import Path

R=Path(r'D:\!Projects\benchmark-models\runtime-prism-b10709-cuda')
M=Path(r'D:\LMStudio\models\prism-ml\Ternary-Bonsai-2-27B-gguf\Ternary-Bonsai-2-27B-PQ2_0.gguf')
BOOK=Path(r'D:\!Projects\benchmark-models\corpus\pg2600.txt')
BASE='http://127.0.0.1:8098'
POINTS=[512,4096,16384,32768,65536,131072,196608,245000,260000]
OUT=Path(os.environ.get('LOCALAPPDATA','.'))/'Temp'/'bonsai_pq2_realctx_results.jsonl'
LOG=Path(os.environ.get('LOCALAPPDATA','.'))/'Temp'/'bonsai-pq2-realctx-server.log'

questions={
512:'Who is Pierre Bezukhov, and why does Anna Pavlovna react anxiously when he enters her drawing room? Answer in 2-3 sentences.',
4096:'What impression does Prince Andrew Bolkonski make when he enters Anna Pavlovna\'s drawing room, and how does he view the people there? Answer briefly.',
16384:'What political topic is discussed in Anna Pavlovna\'s salon at the beginning, and what position does the speaker express about Napoleon? Answer from the excerpt only.',
32768:'Describe the relationship between Prince Andrew and his wife Lisa at the time of the salon scene. Mention her condition and his attitude, using only the excerpt.',
65536:'What does Pierre do or say that makes him stand out from the other guests in the early Petersburg social scenes? Give a concise evidence-based answer.',
131072:'Summarize the main change in Pierre Bezukhov\'s life and social position after he becomes Count Bezukhov. Use only facts present in the supplied text.',
196608:'What role does Freemasonry begin to play in Pierre Bezukhov\'s thinking, and what doubts does he develop about Russian Freemasonry? Answer with evidence from the text.',
245000:'Describe the conflict or tension between Pierre\'s ideals and his practical life in the portion of the novel supplied. Do not invent details beyond the excerpt.',
260000:'Give a concise summary of the major developments involving Pierre and Prince Andrew found in this excerpt. If a detail is not present, say so.'}

def http(path,body=None,timeout=1800):
    if body is None:
        with urllib.request.urlopen(BASE+path,timeout=timeout) as r:return json.loads(r.read())
    req=urllib.request.Request(BASE+path,data=json.dumps(body,ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read())

def toks(s): return len(http('/tokenize',{'content':s},300).get('tokens',[]))

def vram():
    try:
        x=subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.total,memory.free,clocks.current.graphics','--format=csv,noheader'],text=True).strip()
        a=[int(''.join(c for c in z.split()[0] if c.isdigit())) for z in x.split(',')[:3]]
        return {'used_mib':a[0],'total_mib':a[1],'free_mib':a[2],'raw':x}
    except Exception as e:return {'error':repr(e)}

def prefix_for(book,target,overhead=120):
    lo,hi=0,len(book)
    limit=target-overhead
    while lo<hi:
        mid=(lo+hi+1)//2
        if toks(book[:mid])<=limit:lo=mid
        else:hi=mid-1
    return book[:lo]

def monitor(stop, samples):
    while not stop.is_set():
        samples.append((time.time(),vram()))
        time.sleep(.2)

def main():
    book=BOOK.read_text(encoding='utf-8',errors='ignore')
    subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800,2800'],capture_output=True)
    subprocess.run(['taskkill','/F','/IM','llama-server.exe'],capture_output=True)
    time.sleep(3)
    log=LOG.open('w',encoding='utf-8')
    cmd=[str(R/'llama-server.exe'),'-m',str(M),'--host','127.0.0.1','--port','8098','-c','262144','-np','1','-ngl','99','-fa','on','-ctk','q4_0','-ctv','q4_0','-b','2048','-ub','512','--alias','bonsai-pq2-real']
    proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
    for _ in range(240):
        try:
            if http('/health',timeout=10):break
        except Exception:time.sleep(1)
    else:raise RuntimeError('server health timeout')
    rows=[]
    for target in POINTS:
        prefix=prefix_for(book,target)
        actual=toks(prefix)
        q=questions[target]
        prompt=('You are analyzing an excerpt from Leo Tolstoy\'s War and Peace. '
                'Use only the supplied excerpt. Do not guess.\n\nEXCERPT:\n'+prefix+
                '\n\nTASK:\n'+q+'\n\nANSWER:')
        samples=[]; stop=threading.Event(); th=threading.Thread(target=monitor,args=(stop,samples)); th.start()
        t0=time.time()
        try:
            d=http('/completion',{'prompt':prompt,'n_predict':96,'temperature':0,'seed':42,'cache_prompt':True,'slot_id':0},1800)
            err=None
        except Exception as e:d={};err=repr(e)
        wall=round(time.time()-t0,2);stop.set();th.join()
        vs=[x[1] for x in samples if 'used_mib' in x[1]]
        peak=max((x['used_mib'] for x in vs),default=None); before=vs[0] if vs else None; after=vs[-1] if vs else None
        row={'target_tokens':target,'actual_excerpt_tokens':actual,'question':q,'wall_s':wall,'error':err,
             'timings':d.get('timings',{}),'answer':((d.get('content') or '')[:2000]),
             'vram_before':before,'vram_peak_mib':peak,'vram_after':after,'vram_samples':len(vs)}
        rows.append(row);OUT.write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in rows)+'\n',encoding='utf-8');print(json.dumps(row,ensure_ascii=False),flush=True)
    proc.terminate()
    try:proc.wait(20)
    except Exception:proc.kill()
    log.close()
    print('RESULT',OUT,flush=True)
if __name__=='__main__':main()
