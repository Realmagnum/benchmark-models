"""Bounded sequential 256K soak through the gateway, with retained synthetic evidence."""
import argparse,concurrent.futures,ctypes,datetime,json,pathlib,subprocess,threading,time,urllib.request

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model',required=True);p.add_argument('--output-dir',required=True);p.add_argument('--minimum-seconds',type=int,default=1200);a=p.parse_args()
    out=pathlib.Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    if (out/'stability-start.json').exists():raise RuntimeError('Fresh evidence directory required')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));started=time.monotonic();stop=threading.Event();results=[]
    def save(name,obj):(out/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
    def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
    def progress(stage,**kw):
        record=dict(at=stamp(),elapsed=time.monotonic()-started,stage=stage,**kw);save('progress.json',record);print(json.dumps(record),flush=True)
    class Perf(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ['CommitTotal','CommitLimit','CommitPeak','PhysicalTotal','PhysicalAvailable','SystemCache','KernelTotal','KernelPaged','KernelNonpaged','PageSize']]+[(k,ctypes.c_ulong) for k in ['HandleCount','ProcessCount','ThreadCount']]
    def resources():
        while not stop.is_set():
            try:
                m=Perf();m.cb=ctypes.sizeof(m)
                if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(m),m.cb):raise OSError('GetPerformanceInfo')
                gpu=subprocess.run(['nvidia-smi','--query-gpu=memory.used,memory.free,temperature.gpu,power.draw','--format=csv,noheader'],capture_output=True,text=True,timeout=8).stdout.strip()
                row=dict(at=stamp(),elapsed=time.monotonic()-started,gpu=gpu,available_ram_bytes=m.PhysicalAvailable*m.PageSize,commit_bytes=m.CommitTotal*m.PageSize,commit_limit_bytes=m.CommitLimit*m.PageSize)
                with (out/'resources.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
            except Exception as e:
                with (out/'monitor-errors.log').open('a',encoding='utf-8') as f:f.write(str(e)+'\n')
            stop.wait(10)
    def request(label,messages,tokens,cache=False,expected=None):
        payload=dict(model=a.model,messages=messages,max_tokens=tokens,stream=True,temperature=0,seed=42,cache_prompt=cache,chat_template_kwargs={'enable_thinking':False})
        save(label+'.request.json',payload);progress('request-start',label=label,max_output=tokens,cache_prompt=cache)
        begin=time.monotonic();first=None;content='';reasoning='';timings=None;done=False;finish=None;last_event=begin
        req=urllib.request.Request('http://127.0.0.1:9292/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        try:
            with opener.open(req,timeout=1800) as response,(out/(label+'.sse')).open('wb') as raw:
                for line in response:
                    raw.write(line)
                    if time.monotonic()-begin>1800:raise TimeoutError('Request deadline')
                    if line.startswith(b'data: [DONE]'):done=True
                    elif line.startswith(b'data: '):
                        j=json.loads(line[6:]);timings=j.get('timings') or timings
                        for c in j.get('choices',[]):
                            d=c.get('delta',{});v=d.get('content') or '';content+=v;reasoning+=d.get('reasoning_content') or '';finish=c.get('finish_reason') or finish
                            if v and first is None:first=time.monotonic()-begin
                    if time.monotonic()-last_event>10:
                        progress('stream',label=label,request_seconds=time.monotonic()-begin,content_chars=len(content));last_event=time.monotonic()
            correct=None
            if expected is not None:
                try:correct=json.JSONDecoder().raw_decode(content.lstrip())[0]==expected
                except ValueError:correct=False
            r=dict(label=label,at=stamp(),elapsed=time.monotonic()-begin,ttft=first,content=content,reasoning=reasoning,timings=timings,done=done,finish_reason=finish,expected=expected,retrieval_correct=correct)
        except Exception as e:r=dict(label=label,at=stamp(),elapsed=time.monotonic()-begin,error=str(e),done=done,content=content)
        save(label+'.json',r);progress('request-finished',**{k:v for k,v in r.items() if k not in ['at','content','reasoning','expected','elapsed']},request_seconds=r['elapsed'])
        if not r.get('done') or not r.get('finish_reason') or not r.get('timings'):raise RuntimeError('Transport/inference gate failed: '+label)
        return r
    def context(index,lines):
        keys=['ALPHA','BETA','GAMMA','DELTA','EPSILON'];values=[f'{word}-{2000+index*137+i*719}' for i,word in enumerate(['CEDAR','ROBIN','ASPEN','OTTER','BIRCH'])];expected=dict(zip(keys,values));parts=[f'Independent archive session {index}.\n'];last=0
        for key,value,fraction in zip(keys,values,[0,.25,.5,.75,.95]):
            at=int(lines*fraction);parts+=['The archive entry contains ordinary reference information.\n'*(at-last),f'Record {key} has value {value}.\n'];last=at
        parts+=['The archive entry contains ordinary reference information.\n'*(lines-last),'Return a JSON object containing exactly ALPHA, BETA, GAMMA, DELTA and EPSILON with their stored values, no markdown fences. Then write a very detailed handbook with 32 numbered sections on backup design, operational failure modes, recovery drills and verification for a small business. Include distinct concrete examples and checklists in each section. Aim for at least 10000 words. Do not repeat the archive filler.']
        return [{'role':'user','content':''.join(parts)}],expected
    save('stability-start.json',dict(at=stamp(),model=a.model,minimum_seconds=a.minimum_seconds,cases=[{'lines':27760,'output':1024},{'lines':28880,'output':1024},{'lines':28320,'output':4096}],note='actual native prompt counts are measured, not estimated as confirmed'))
    monitor=threading.Thread(target=resources,daemon=True);monitor.start();progress('start')
    try:
        for i,(lines,tokens) in enumerate([(27760,1024),(28880,1024),(28320,4096)]):
            messages,expected=context(i+1,lines);r=request(f'fresh-{i+1}',messages,tokens,expected=expected);results.append(r)
            t=r['timings']
            if t.get('cache_n')!=0:raise RuntimeError('Fresh prompt reused cache')
            if t.get('prompt_n',0)+t.get('predicted_n',0)>262144:raise RuntimeError('Context accounting exceeds allocation')
        # Continue the last real conversation, preserving its large prefix and answer.
        continuation=messages+[{'role':'assistant','content':r['content']},{'role':'user','content':'Now return only the JSON object of the five original record values. No explanation.'}]
        results.append(request('long-followup',continuation,256,cache=True,expected=expected))
        extension=0
        while time.monotonic()-started<a.minimum_seconds and extension<8:
            extension+=1
            extra=messages+[{'role':'assistant','content':r['content']},{'role':'user','content':f'Additional independent recovery drill {extension}: write a detailed new incident response playbook, at least 3000 words, with concrete verification procedures.'}]
            results.append(request(f'steady-{extension}',extra,1024,cache=True))
        # One inference slot: two simultaneous HTTP clients test admission/queue recovery.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(request,f'queue-{i}',[{'role':'user','content':'Return only the number 42.'}],16) for i in range(2)]
            results.extend(j.result() for j in jobs)
        summary=dict(at=stamp(),elapsed_seconds=time.monotonic()-started,model=a.model,completed_requests=len(results),transport_errors=0,retrieval_failures=[x['label'] for x in results if x.get('retrieval_correct') is False],queue_answers=[x['content'] for x in results if x['label'].startswith('queue-')],minimum_duration_met=time.monotonic()-started>=a.minimum_seconds,results=[{k:v for k,v in x.items() if k not in ['content','reasoning']} for x in results])
        save('stability-summary.json',summary);progress('complete',completed_requests=len(results),retrieval_failures=summary['retrieval_failures'])
    except Exception as e:
        save('stability-failure.json',dict(at=stamp(),elapsed_seconds=time.monotonic()-started,error=str(e),completed=[x['label'] for x in results]));progress('failed',error=str(e));raise
    finally:stop.set();monitor.join(timeout=12)

if __name__=='__main__':main()
