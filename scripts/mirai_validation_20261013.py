"""Isolated Mirai validation. Never stops a process it did not start."""
import argparse, concurrent.futures, ctypes, hashlib, json, os, pathlib, socket
import subprocess, sys, threading, time, traceback, urllib.request
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADA = pathlib.Path(r'D:\AI\projects\mirai-s-ada')
BIN = ADA / 'bin/llama-server.exe'
EXPECTED = '5aa4365c3362983e52ff71d8ec2452c2e2e199e299f91594dc85523aa62a43ce'

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(8*1024*1024), b''): h.update(b)
    return h.hexdigest()

def save(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

class Runner:
    def __init__(self, out, port):
        self.out, self.port, self.base = out, port, f'http://127.0.0.1:{port}'
        self.proc = None
        self.stop_event = threading.Event()
        self.active = 'init'
        self.overlap = set()
        self.result = []
        self.profile = None

    def log(self, s):
        print(datetime.now(timezone.utc).isoformat() + ' ' + s, flush=True)

    def api(self, path, payload=None, timeout=30):
        req = urllib.request.Request(self.base+path, data=None if payload is None else json.dumps(payload).encode(),
                                     headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r: return json.load(r)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try: self.proc.wait(timeout=15)
            except subprocess.TimeoutExpired: self.proc.kill(); self.proc.wait(timeout=15)
        self.proc = None
        if hasattr(self, 'logfile'): self.logfile.close()

    def launch(self, tag, spec='hybrid4'):
        self.stop()
        with socket.socket() as s: s.bind(('127.0.0.1',self.port))
        env = os.environ.copy()
        env.update(GGML_CUDA_SHARED_POOL='1', GGML_MIRAI_PREFILL_PLANES='ffn',
                   GGML_CUDA_BATCH_INVARIANT='1', GGML_MIRAI_LEVELS_MIB='128', LLAMA_MTP_DRAFT_UBATCH='256')
        args = [str(BIN), '-m','models/Qwen3.8-27B-S-mirai.gguf','--alias','Mirai-S-27B',
                '--chat-template-file','templates/bonsai-template.jinja','--jinja',
                '-c','524288','-np','2','--slots','--kv-unified','--cache-ram','16384',
                '--kv-vram-cells','230000','-ctk','q4_0','-ctv','q4_0','-ctkd','q4_0','-ctvd','q4_0',
                '-ngl','99','-fa','on','--kq-mask-packed','-b','2048','-ub','1024',
                '--control-vector-scaled','models/Qwen3.8-27B-S-mirai-refusal-direction.gguf:1.0',
                '--cvec-mode','project','--backend-sampling','--prio','2','--poll','100',
                '--host','127.0.0.1','--port',str(self.port),'--metrics']
        if spec == 'hybrid4':
            args += ['--spec-type','draft-mtp,ngram-simple','--spec-draft-n-max','4',
                     '--spec-draft-n-max-tail','2','--spec-draft-window','8192',
                     '--spec-ngram-simple-size-n','4','--spec-ngram-simple-size-m','32']
        elif spec == 'mtp3':
            args += ['--spec-type','draft-mtp','--spec-draft-n-max','3','--spec-draft-window','8192']
        else: args += ['--spec-type','none']
        self.logfile = open(self.out/f'{tag}_server.log','wb')
        self.proc = subprocess.Popen(args, cwd=ADA, env=env, stdout=self.logfile, stderr=subprocess.STDOUT,
                                     creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.profile = spec
        save(self.out/f'{tag}_launch.json', {'pid':self.proc.pid,'args':args,
             'env':{k:env[k] for k in env if k.startswith(('GGML_','LLAMA_MTP_'))},'start_utc':datetime.now(timezone.utc).isoformat()})
        for _ in range(180):
            if self.proc.poll() is not None: raise RuntimeError(f'server exit {self.proc.returncode}, see {tag}_server.log')
            try:
                if self.api('/health',timeout=2).get('status') == 'ok': break
            except Exception: pass
            time.sleep(1)
        else: raise TimeoutError('server startup 180 seconds')
        slots = self.api('/slots')
        save(self.out/f'{tag}_slots.json',slots)
        if len(slots)!=2 or any(s.get('n_ctx') != 262144 for s in slots): raise RuntimeError(f'unexpected slots {slots}')
        self.log(f'LAUNCHED {tag}, pid={self.proc.pid}, 2x262144')

    def monitor(self):
        with open(self.out/'telemetry.jsonl','a',encoding='utf-8') as f:
            while not self.stop_event.is_set():
                rec = {'utc':datetime.now(timezone.utc).isoformat(),'phase':self.active,'profile':self.profile}
                try:
                    rec['gpu'] = subprocess.check_output(['nvidia-smi','--query-gpu=memory.used,memory.free,utilization.gpu,temperature.gpu,clocks.current.graphics,clocks.current.memory,power.draw','--format=csv,noheader,nounits'],text=True,timeout=5).strip()
                    class MEM(ctypes.Structure):
                        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(x,ctypes.c_ulonglong) for x in ['totalPhys','availPhys','totalPage','availPage','totalVirtual','availVirtual','availExtended']]
                    m=MEM(); m.length=ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
                    rec['host_avail_mib']=m.availPhys//1048576
                    try:
                        rec['slots']=self.api('/slots',timeout=2)
                        if sum(bool(s.get('is_processing')) for s in rec['slots'])==2: self.overlap.add(self.active)
                    except Exception: pass
                    f.write(json.dumps(rec,ensure_ascii=False)+'\n'); f.flush()
                except Exception as e:
                    f.write(json.dumps({'phase':self.active,'error':str(e)})+'\n'); f.flush()
                self.stop_event.wait(2)

    def tokens(self, text): return self.api('/tokenize',{'content':text,'add_special':False},timeout=180)['tokens']

    def completion(self, tag, prompt, expected=None, slot=0, temperature=0, n=96, barrier=None):
        payload={'prompt':prompt,'id_slot':slot,'n_predict':n,'temperature':temperature,'top_p':0.95,'top_k':20,
                 'seed':7,'stream':True,'cache_prompt':False}
        save(self.out/f'{tag}_request.json',payload)
        if barrier: barrier.wait(timeout=30)
        begin=time.perf_counter(); first=None; chunks=[]; content=''; final={}
        try:
            req=urllib.request.Request(self.base+'/completion',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=3600) as r:
                for line in r:
                    if not line.startswith(b'data: '): continue
                    raw=line[6:].strip()
                    if raw==b'[DONE]': break
                    part=json.loads(raw); chunks.append(part)
                    if part.get('content') and first is None: first=time.perf_counter()-begin
                    content+=part.get('content','')
                    if part.get('stop') is True: final=part
            data={'tag':tag,'slot':slot,'input_tokens':len(prompt) if isinstance(prompt,list) else None,
                  'content':content,'ttft_seconds':first,'wall_seconds':time.perf_counter()-begin,
                  'final':final,'chunks':chunks,'expected':expected,'profile':self.profile}
            actual=final.get('tokens_evaluated',final.get('timings',{}).get('prompt_n'))
            data['actual_tokens']=actual
            if expected:
                data['retrieval_pass']=content.strip().split()==expected
                data['capacity_pass']=(data['retrieval_pass'] and actual==len(prompt)
                    and final.get('truncated') is False and final.get('id_slot')==slot and final.get('stop') is True)
            save(self.out/f'{tag}_response.json',data)
            self.log(f'{tag}: input={actual} TG={final.get("timings",{}).get("predicted_per_second")} pass={data.get("capacity_pass")} wall={data["wall_seconds"]:.1f}s')
            return data
        except Exception as e:
            data={'tag':tag,'slot':slot,'error':str(e),'error_type':type(e).__name__,
                  'wall_seconds':time.perf_counter()-begin,'exit_code':self.proc.poll() if self.proc else None,'capacity_pass':False}
            save(self.out/f'{tag}_response.json',data); self.log(f'{tag}: ERROR {data}'); return data

    def prompt(self, corpus_tokens, count, slot, tag):
        keys=[hashlib.sha256(f'{tag}-{slot}-{i}'.encode()).hexdigest()[:12].upper() for i in range(3)]
        head=self.tokens(f'<|im_start|>system\nRead the supplied document and retrieve the explicitly labelled keys. Output only the three keys requested in order.<|im_end|>\n<|im_start|>user\nDocument {tag} slot {slot}:\n')
        tail=self.tokens('\nEnd of document. What are RECORD_A, RECORD_B and RECORD_C? Reply with their exact values separated by spaces and no explanation.<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
        needles=[self.tokens(f'\n[RECORD_{chr(65+i)} = {keys[i]}]\n') for i in range(3)]
        budget=count-len(head)-len(tail)-sum(map(len,needles)); size=budget//2
        offset=0 if slot==0 else len(corpus_tokens)//2
        background=corpus_tokens[offset:offset+budget]
        if len(background)!=budget: raise ValueError('insufficient real corpus tokens; refusing repetition')
        prompt=head+needles[0]+background[:size]+needles[1]+background[size:]+needles[2]+tail
        assert len(prompt)==count
        return prompt,keys

    def smoke(self):
        self.active='smoke'
        for slot in [0,1]:
            keys=[f'SLOT{slot}_OK']
            p=self.tokens(f'<|im_start|>user\nReply exactly SLOT{slot}_OK<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
            r=self.completion(f'smoke_slot{slot}',p,keys,slot,n=30)
            self.result.append(r)
            if not r.get('capacity_pass'): raise RuntimeError(f'slot {slot} smoke failed')

    def ladder(self, steps):
        corpus=ROOT/'corpus/pg2600.txt'
        text=corpus.read_text(encoding='utf-8-sig')
        if len(text)<1000000 or '404 Not Found' in text[:2000]: raise ValueError('invalid corpus')
        corpus_tokens=self.tokens(text)
        save(self.out/'corpus_manifest.json',{'path':str(corpus),'sha256':sha(corpus),'chars':len(text),'tokens':len(corpus_tokens),
                                             'repeated':False,'slot0_offset':0,'slot1_offset':len(corpus_tokens)//2})
        for count in steps:
            for mode in ['single','dual']:
                tag=f'{mode}_{count}'; self.active=tag
                self.launch(tag)
                ps=[self.prompt(corpus_tokens,count,s,tag) for s in range(2 if mode=='dual' else 1)]
                if mode=='single': rs=[self.completion(tag+'_s0',*ps[0],slot=0)]
                else:
                    barrier=threading.Barrier(2)
                    with concurrent.futures.ThreadPoolExecutor(2) as ex:
                        futures=[ex.submit(self.completion,tag+f'_s{s}',p,k,s,barrier=barrier) for s,(p,k) in enumerate(ps)]
                        rs=[f.result() for f in futures]
                overlap=tag in self.overlap
                self.result += rs
                save(self.out/'results.json',{'results':self.result,'dual_overlap_phases':sorted(self.overlap),'status':'running'})
                if mode=='dual' and not overlap: raise RuntimeError(f'{tag}: simultaneous busy slots not observed')
                if any('error' in r for r in rs): raise RuntimeError(f'{tag}: infrastructure failure; ladder stopped')
                if any(not r.get('capacity_pass') for r in rs): self.log(f'{tag}: retrieval/capacity FAIL, continuing for diagnosis')

    def performance(self):
        prompts=[
          'Write a complete Python module from scratch with merge_intervals(intervals), stable_topological_sort(nodes, edges), and an LRUCache class with get and put. Include type hints, edge cases and ten unittest cases. Do not quote source material. Code only.',
          'Write a complete Python implementation of a monotonic TTL cache with injectable clock and locking, get/set/delete/cleanup_expired; include twelve edge case unittest tests. Code only.',
          'Write a complete Python module implementing a streaming UTF-8 line decoder that accepts arbitrary byte chunk boundaries, emits lines, handles CRLF, rejects invalid UTF-8 and flushes a final line; include twelve tests. Code only.']
        for spec in ['none','mtp3','hybrid4']:
            self.active=f'performance_{spec}'
            self.launch(self.active,spec)
            from mirai_validation_quality import run
            run(self.base,self.out/f'quality_{spec}')
            self.completion(f'{spec}_warmup',self.tokens('<|im_start|>user\nSay hello.<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n'),n=16)
            for temp in [0.0,1.0]:
                for i,p in enumerate(prompts):
                    tag=f'perf_{spec}_t{temp}_r{i}'
                    token_prompt=self.tokens('<|im_start|>user\n'+p+'<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
                    r=self.completion(tag,token_prompt,temperature=temp,n=768)
                    self.result.append(r)
                    save(self.out/'results.json',{'results':self.result,'dual_overlap_phases':sorted(self.overlap),'status':'running'})
                    if 'error' in r: raise RuntimeError(f'{tag}: infrastructure failure')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--port',type=int,default=18110)
    ap.add_argument('--steps',default='128000,150000,180000,200000,250000')
    ap.add_argument('--phase',choices=['capacity','performance','all','smoke'],default='all')
    ap.add_argument('--output',type=pathlib.Path)
    a=ap.parse_args()
    out=a.output or pathlib.Path(r'D:\AI\evidence\benchmark-models\mirai-s-20261013')/('mirai_validation_20261013_'+datetime.now().strftime('%H%M%S'))
    out.mkdir(parents=True,exist_ok=False)
    r=Runner(out,a.port); status='running'; error=None
    manifest={'created_utc':datetime.now(timezone.utc).isoformat(),'output':str(out),'argv':sys.argv,
              'binary':str(BIN),'binary_sha256':sha(BIN),
              'runtime_sha256':{p.name:sha(p) for p in sorted((ADA/'bin').glob('*.dll'))},
              'model_sha256':sha(ADA/'models/Qwen3.8-27B-S-mirai.gguf'),
              'template_sha256':sha(ADA/'templates/bonsai-template.jinja'),
              'control_vector_sha256':sha(ADA/'models/Qwen3.8-27B-S-mirai-refusal-direction.gguf'),
              'binary_version':subprocess.check_output([str(BIN),'--version'],stderr=subprocess.STDOUT,text=True),
              'gpu':subprocess.check_output(['nvidia-smi','--query-gpu=name,driver_version,memory.total','--format=csv'],text=True),
              'ada_commit':subprocess.check_output(['git','-C',str(ADA),'rev-parse','HEAD'],text=True).strip(),
              'benchmark_commit':subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()}
    save(out/'manifest.json',manifest)
    if manifest['model_sha256']!=EXPECTED: raise RuntimeError('model SHA256 mismatch')
    lock=subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800'],capture_output=True,text=True)
    save(out/'clock_lock.json',{'returncode':lock.returncode,'stdout':lock.stdout,'stderr':lock.stderr})
    monitor=threading.Thread(target=r.monitor,daemon=True); monitor.start()
    try:
        r.launch('initial'); r.smoke()
        if a.phase in ['smoke','all','capacity']:
            from mirai_validation_quality import run
            r.active='quality'; quality=run(r.base,out/'quality')
        if a.phase in ['all','capacity']: r.ladder([int(x) for x in a.steps.split(',')])
        if a.phase in ['all','performance']: r.performance()
        status='completed'
    except Exception as e:
        status='failed'; error={'type':type(e).__name__,'message':str(e),'trace':traceback.format_exc()}
        r.log(f'VALIDATION FAILED: {e}')
    finally:
        exit_code=r.proc.poll() if r.proc else None
        r.stop(); r.stop_event.set(); monitor.join(timeout=10)
        reset=subprocess.run(['nvidia-smi','--reset-gpu-clocks'],capture_output=True,text=True)
        save(out/'clock_reset.json',{'returncode':reset.returncode,'stdout':reset.stdout,'stderr':reset.stderr})
        verdict={'capacity_all_passed':all(x.get('capacity_pass',True) for x in r.result),
                 'quality_all_passed':locals().get('quality',{}).get('all_passed'),
                 'meaning':'execution status and test verdicts are separate'}
        save(out/'results.json',{'status':status,'verdict':verdict,'error':error,'results':r.result,'dual_overlap_phases':sorted(r.overlap),'server_exit_before_cleanup':exit_code})
        r.log(f'FINISHED status={status} evidence={out}')
    return 0 if status=='completed' else 1

if __name__=='__main__': sys.exit(main())
