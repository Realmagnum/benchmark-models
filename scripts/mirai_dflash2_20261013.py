"""Pinned DFlash2 compatibility gate and isolated comparison on the selected ADA binary."""
import hashlib, json, os, pathlib, socket, subprocess, sys, threading, time, traceback, urllib.request
from datetime import datetime, timezone
from mirai_validation_20261013 import Runner, ROOT, ADA, BIN, EXPECTED, sha, save

OUT = pathlib.Path(r'D:\AI\evidence\benchmark-models\mirai-s-20261013') / f'mirai_dflash2_20261013_{datetime.now():%Y%m%d_%H%M%S}'
if '--output' in sys.argv: OUT=pathlib.Path(sys.argv[sys.argv.index('--output')+1]).resolve()
DRAFT_DIR = pathlib.Path(r'D:\AI\models\hf\incoai\Qwen3.8-27B-DFlash2-GGUF')
PERFORMANCE_EVIDENCE = pathlib.Path(r'D:\AI\evidence\benchmark-models\mirai-s-20261013\mirai_validation_20261013_performance')
NAME = 'Qwen3.8-27B-DFlash2-Q4_K_M.gguf'
MODEL_ID = 'incoai/Qwen3.8-27B-DFlash2-GGUF'
EXPECTED_DRAFT = '1a25c56858e1ebe93f2718ac1d49d1151f9323325c1bbfd6209370f4db131ebd'

def status(stage, **kwargs):
    save(OUT/'status.json', {'stage':stage, 'utc':datetime.now(timezone.utc).isoformat(), **kwargs})
    print(stage, kwargs, flush=True)

def download():
    with urllib.request.urlopen(f'https://huggingface.co/api/models/{MODEL_ID}?blobs=true',timeout=60) as r:
        meta=json.load(r)
    item=next(x for x in meta['siblings'] if x['rfilename']==NAME)
    assert item['lfs']['sha256']==EXPECTED_DRAFT
    save(OUT/'draft_source.json', {'repo':MODEL_ID,'revision':meta['sha'],'file':item})
    DRAFT_DIR.mkdir(parents=True,exist_ok=True)
    dest=DRAFT_DIR/NAME
    if dest.exists():
        if sha(dest)!=EXPECTED_DRAFT: raise RuntimeError('Existing draft has wrong SHA256; preserved')
        return dest
    part=dest.with_suffix('.gguf.part')
    status('downloading',bytes_expected=item['size'],revision=meta['sha'])
    url=f'https://huggingface.co/{MODEL_ID}/resolve/{meta["sha"]}/{NAME}'
    done=part.stat().st_size if part.exists() else 0
    request=urllib.request.Request(url,headers={'Range':f'bytes={done}-'} if done else {})
    with urllib.request.urlopen(request,timeout=60) as r:
        if done and r.status!=206: done=0
        if done and not r.headers.get('Content-Range','').startswith(f'bytes {done}-'):
            raise RuntimeError('Unexpected Content-Range for pinned resume')
        with part.open('ab' if done else 'wb') as f:
            last=time.monotonic()
            while b:=r.read(8*1024*1024):
                f.write(b); done+=len(b)
                if time.monotonic()-last>15:
                    status('downloading',bytes_done=done,bytes_expected=item['size']); last=time.monotonic()
    if part.stat().st_size!=item['size'] or sha(part)!=EXPECTED_DRAFT:
        raise RuntimeError('Downloaded drafter hash/size mismatch')
    part.rename(dest)
    return dest

class DFlashRunner(Runner):
    def prompt(self, corpus_tokens, count, slot, tag):
        keys=[hashlib.sha256(f'{tag}-{slot}-{i}'.encode()).hexdigest()[:12].upper() for i in range(3)]
        head=self.tokens(f'<|im_start|>system\nRead the supplied document and follow the request at its end. Return only the requested content.<|im_end|>\n<|im_start|>user\nDocument {tag} slot {slot}:\n')
        tail=self.tokens('\nEnd of document. What are RECORD_A, RECORD_B and RECORD_C? Reply with their exact values separated by spaces and no explanation.<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
        needles=[self.tokens(f'\n[RECORD_{chr(65+i)} = {keys[i]}]\n') for i in range(3)]
        budget=count-len(head)-len(tail)-sum(map(len,needles)); offset=0 if slot==0 else len(corpus_tokens)//2
        background=corpus_tokens[offset:offset+budget]; mid=budget//2
        if len(background)!=budget: raise RuntimeError('Insufficient real corpus')
        result=head+needles[0]+background[:mid]+needles[1]+background[mid:]+needles[2]+tail
        assert len(result)==count
        return result,keys

    def launch(self, tag, spec='dflash2_n7'):
        self.stop()
        self.active=tag
        with socket.socket() as s: s.bind(('127.0.0.1',self.port))
        baseline=json.loads((PERFORMANCE_EVIDENCE/'performance_none_launch.json').read_text('utf-8'))
        args=baseline['args'][:]
        assert args[0]==str(BIN) and args[-2:]==['--spec-type','none']
        args[args.index('--port')+1]=str(self.port)
        if spec.startswith('dflash2'):
            n=spec.rsplit('n',1)[1]
            args[-1]='draft-dflash'
            args += ['--spec-draft-model',str(DRAFT_DIR/NAME),'--spec-draft-ngl','99',
                     '--spec-draft-n-max',n,'--spec-draft-window','8192']
        elif spec=='mtp3':
            args[-1]='draft-mtp'
            args += ['--spec-draft-n-max','3','--spec-draft-window','8192']
        else: assert spec=='none'
        if tag=='dflash2_gate': args += ['--verbosity','5']
        env=os.environ.copy(); env.update(baseline['env'])
        self.logfile=(self.out/f'{tag}_server.log').open('wb')
        self.proc=subprocess.Popen(args,cwd=ADA,env=env,stdout=self.logfile,stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.profile=spec
        save(self.out/f'{tag}_launch.json',{'pid':self.proc.pid,'args':args,'env':baseline['env']})
        for _ in range(180):
            if self.proc.poll() is not None: raise RuntimeError(f'server exit {self.proc.returncode}: {tag}_server.log')
            try:
                if self.api('/health',timeout=2).get('status')=='ok': break
            except Exception: pass
            time.sleep(1)
        else: raise TimeoutError('startup 180s')
        slots=self.api('/slots'); save(self.out/f'{tag}_slots.json',slots)
        if len(slots)!=2 or any(s.get('n_ctx')!=262144 for s in slots): raise RuntimeError(f'Wrong slots {slots}')
        self.log(f'LAUNCHED {tag} 2x262144')

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'dflash2_gate_launch.json').exists(): raise RuntimeError('Preserve previous inference evidence: use a new output directory')
    r=DFlashRunner(OUT,18112); monitor=None; locked=False
    try:
        draft=download()
        status('hashing_runtime')
        manifest={'binary':str(BIN),'draft':str(draft),'draft_sha256':sha(draft),
                  'binary_sha256':sha(BIN),'template_sha256':sha(ADA/'templates/bonsai-template.jinja'),
                  'control_vector_sha256':sha(ADA/'models/Qwen3.8-27B-S-mirai-refusal-direction.gguf'),
                  'corpus_sha256':sha(ROOT/'corpus/pg2600.txt'),
                  'target_sha256':sha(ADA/'models/Qwen3.8-27B-S-mirai.gguf'),
                  'runtime_sha256':{p.name:sha(p) for p in sorted((ADA/'bin').glob('*.dll'))},
                  'binary_version':subprocess.check_output([str(BIN),'--version'],stderr=subprocess.STDOUT,text=True),
                  'parent_ada_commit':subprocess.check_output(['git','-C',str(ADA),'rev-parse','HEAD'],text=True).strip(),
                  'baseline_args_source':'mirai_validation_20261013_performance/performance_none_launch.json'}
        save(OUT/'manifest.json',manifest)
        assert manifest['target_sha256']==EXPECTED
        lock=subprocess.run(['nvidia-smi','--lock-gpu-clocks=2800'],capture_output=True,text=True)
        save(OUT/'clock_lock.json',{'returncode':lock.returncode,'stdout':lock.stdout,'stderr':lock.stderr}); locked=True
        monitor=threading.Thread(target=r.monitor,daemon=True); monitor.start()
        status('compatibility_startup')
        r.launch('dflash2_gate')
        log=(OUT/'dflash2_gate_server.log').read_text('utf-8',errors='replace')
        # A valid DFlash load is insufficient: require explicit DFlash2 detection.
        detected=[l for l in log.splitlines() if 'DFlash2 conv kernel' in l]
        save(OUT/'gate_detection.json',{'dflash2_detected':bool(detected),'detection_lines':detected})
        if not detected: raise RuntimeError('No explicit DFlash2 selector/conv detection in loader log')
        r.smoke()
        from mirai_validation_quality import run
        q=run(r.base,OUT/'quality_dflash2')
        if q['errors']: raise RuntimeError('Infrastructure errors in quality gate')
        failed=[c['name'] for c in q['cases'] if c['status']!='pass']
        status('compatibility_passed',quality_passed=q['passed'],quality_total=len(q['cases']),quality_failures=failed)
        if any(name!='arithmetic_integer' for name in failed):
            raise RuntimeError('DFlash2 quality gate has additional failures beyond the known common arithmetic case')
        # Controlled depth matrix: fresh server per arm/depth, identical native tokens.
        corpus=r.tokens((ROOT/'corpus/pg2600.txt').read_text('utf-8-sig'))
        for depth in [16000,64000,128000]:
            prompt,keys=r.prompt(corpus,depth,0,f'paired_{depth}')
            for spec in ['none','mtp3','dflash2_n3','dflash2_n7']:
                tag=f'{spec}_{depth}'; status('depth_comparison',depth=depth,profile=spec)
                r.launch(tag,spec)
                retrieval=r.completion(tag+'_retrieval',prompt,keys,n=96)
                r.result.append(retrieval)
                if not retrieval.get('capacity_pass'): raise RuntimeError(f'{tag}: retrieval/infrastructure failed')
                # Sustained output is an extraction task, not a novel-code quality measurement.
                old_tail=r.tokens('\nEnd of document. What are RECORD_A, RECORD_B and RECORD_C? Reply with their exact values separated by spaces and no explanation.<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
                new_tail=r.tokens('\nEnd of document. Return the first 600 words of the document text immediately AFTER the RECORD_A marker, verbatim. Exclude all labelled RECORD markers. No introduction, explanation or formatting.<|im_end|>\n<|im_start|>assistant\n<think>\n</think>\n')
                assert prompt[-len(old_tail):]==old_tail
                sustained=prompt[:-len(old_tail)]+new_tail
                for rep in range(3):
                    result=r.completion(tag+f'_decode_r{rep}',sustained,n=768)
                    r.result.append(result)
                    if 'error' in result: raise RuntimeError(f'{tag}: decode infrastructure failure')
                    final=result['final']; actual=final.get('tokens_evaluated',final.get('timings',{}).get('prompt_n'))
                    result['decode_measurement_valid']=(final.get('stop') is True and final.get('truncated') is False
                        and actual==len(sustained) and final.get('id_slot')==0
                        and final.get('tokens_predicted',final.get('timings',{}).get('predicted_n',0))>=512)
                    # The source begins with the real corpus; compare the first 100 words.
                    expected_words=(ROOT/'corpus/pg2600.txt').read_text('utf-8-sig').split()[:100]
                    result['copy_prefix_pass']=result['content'].split()[:100]==expected_words
                    result['workload']='fixed output window, copying real corpus prefix; not novel-code quality'
                    save(OUT/'results.json',{'results':r.result})
                    if not result['decode_measurement_valid']: raise RuntimeError(f'{tag}: invalid or short sustained decode')
        status('completed',requests=len(r.result),quality_passed=q['passed'])
    except Exception as e:
        status('failed',error=str(e),traceback=traceback.format_exc())
        save(OUT/'results.json',{'results':r.result})
        raise
    finally:
        r.stop_event.set()
        if monitor: monitor.join(timeout=10)
        r.stop()
        if locked:
            reset=subprocess.run(['nvidia-smi','--reset-gpu-clocks'],capture_output=True,text=True)
            save(OUT/'clock_reset.json',{'returncode':reset.returncode,'stdout':reset.stdout,'stderr':reset.stderr})

if __name__=='__main__': main()
