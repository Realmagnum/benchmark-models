"""Finish the already started capacity validation, then run controls and report.

No scheduler, messages, repo publication or broad process termination.
"""
import argparse, ctypes, hashlib, json, pathlib, statistics, subprocess, sys, time
from datetime import datetime, timezone

ROOT=pathlib.Path(__file__).resolve().parent.parent
ADA=pathlib.Path(r'D:\AI\projects\mirai-s-ada')

def write(path, data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''): h.update(b)
    return h.hexdigest()

def alive(pid):
    handle=ctypes.windll.kernel32.OpenProcess(0x1000,False,pid)
    if not handle: return False
    code=ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(handle,ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(handle)
    return code.value==259

def strict_checks(folder):
    rows=[]
    for p in sorted(folder.glob('*_response.json')):
        r=json.loads(p.read_text(encoding='utf-8'))
        if not r.get('expected'): continue
        fin=r.get('final',{}); expected=r['expected']
        checks={'exact_ordered_answer':r.get('content','').strip().split()==expected,
                'exact_input_count':fin.get('tokens_evaluated')==r.get('input_tokens'),
                'final_sse_received':fin.get('stop') is True,'correct_slot':fin.get('id_slot')==r.get('slot'),
                'not_truncated':fin.get('truncated') is False,'cold_prompt':fin.get('timings',{}).get('cache_n')==0}
        rows.append({'tag':r['tag'],'passed':all(checks.values()),'checks':checks,'prompt_tokens':fin.get('tokens_evaluated'),
                     'ttft_seconds':r.get('ttft_seconds'),'wall_seconds':r.get('wall_seconds'),
                     'tg':fin.get('timings',{}).get('predicted_per_second'), 'tokens':fin.get('timings',{}).get('predicted_n')})
    result={'checks':rows,'completed_checks':len(rows),'planned_checks':17,
            'all_completed_checks_passed':bool(rows) and all(r['passed'] for r in rows),
            'all_passed':len(rows)==17 and all(r['passed'] for r in rows),
            'scope':'strict post-verification of full saved responses, not success from execution status'}
    write(folder/'strict_verdict.json',result)
    return result

def metrics(folder):
    result={}
    for p in folder.glob('perf_*_response.json'):
        r=json.loads(p.read_text(encoding='utf-8')); fin=r.get('final',{}); t=fin.get('timings',{})
        temp=r['tag'].split('_t',1)[-1].split('_r')[0]
        key=r.get('profile','unknown')+'/temp='+temp
        row={'tag':r['tag'],'tg':t.get('predicted_per_second'),'tokens':t.get('predicted_n'),
             'ttft_seconds':r.get('ttft_seconds'),'wall_seconds':r.get('wall_seconds'),
             'draft_acceptance':t.get('draft_n_accepted',0)/t['draft_n'] if t.get('draft_n') else None,
             'stop_type':fin.get('stop_type'),'complete_sse':fin.get('stop') is True}
        result.setdefault(key,[]).append(row)
    for key,rows in result.items():
        usable=[x['tg'] for x in rows if x['complete_sse'] and x.get('tokens',0)>=512 and x.get('tg')]
        result[key]={'runs':rows,'eligible_count':len(usable),'median_tg':statistics.median(usable) if usable else None}
    return result

def report(state, capacity, perf):
    qpath=capacity/'quality/quality_summary.json'
    q=json.loads(qpath.read_text(encoding='utf-8')) if qpath.exists() else {}
    cv=strict_checks(capacity)
    pv=metrics(perf) if perf.exists() else {}
    profile_quality={}
    if perf.exists():
        for p in perf.glob('quality_*/quality_summary.json'):
            pq=json.loads(p.read_text(encoding='utf-8'))
            profile_quality[p.parent.name]={k:pq.get(k) for k in ['passed','failed','errors','all_passed']}
    state.update(capacity_verdict=cv,performance_metrics=pv,quality={k:q.get(k) for k in ['passed','failed','errors','all_passed']},
                 profile_quality=profile_quality,
                 all_tests_passed=(state['status']=='completed' and cv['all_passed'] and q.get('all_passed') is True
                                   and len(profile_quality)==3 and all(v['all_passed'] for v in profile_quality.values())))
    lines=['\n## Автоматический итог проверки', '', f'Обновлено: {datetime.now(timezone.utc).isoformat()}.', '',
           f'Состояние выполнения: **{state["status"]}**. Короткое качество: {q.get("passed",0)}/{q.get("planned_cases",0)}; ошибки модели и инфраструктуры разделены. Проверок ёмкости завершено {cv["completed_checks"]}/{cv["planned_checks"]}; значение all_tests_passed={state["all_tests_passed"]}.', '',
           '| Проверка | Токены входа | PASS | TTFT, с | TG, ток/с |', '|---|---:|---|---:|---:|']
    for row in cv['checks']:
        lines.append(f'| {row["tag"]} | {row["prompt_tokens"]} | {row["passed"]} | {row.get("ttft_seconds") or 0:.2f} | {row.get("tg") or 0:.2f} |')
    if pv:
        lines+=['','Новая генерация: медиана TG только по ответам ≥512 токенов с финальным SSE. Выход может быть ограничен n_predict=768; функциональное качество этих длинных модулей не подтверждалось. Короткий исполняемый код проверен отдельно.','','| Профиль / температура | Пригодных повторов | Медиана TG |','|---|---:|---:|']
        for key,val in pv.items(): lines.append(f'| {key} | {val["eligible_count"]} | {val["median_tg"] or 0:.2f} |')
    if profile_quality:
        lines+=['','Короткое качество в контрольных профилях:','','| Профиль | PASS | FAIL | ERROR |','|---|---:|---:|---:|']
        for key,val in profile_quality.items(): lines.append(f'| {key} | {val["passed"]} | {val["failed"]} | {val["errors"]} |')
    lines+=['',f'Evidence ёмкости: `{capacity}`.',f'Evidence контролей: `{perf}`.',
            '', 'Raw capacity использует native /completion и заранее токенизированные chat markers; прохождение не доказывает максимальную ёмкость через Jinja /v1/chat/completions. Первый живой прогон размещает средний ключ на ~33% текста. Начало и конец проверяются отдельно. Два занятых слота фиксируются телеметрией.',
            '', 'Это проверка выбранного ADA-профиля с control vector. C19, полный quality-suite, cache/interleaving regression, без-векторное сравнение, DFlash2 и многосуточная стабильность остаются отдельными этапами.']
    path=ROOT/'docs/RESULTS/2026-10-13_mirai-s-audit-and-validation.md'
    text=path.read_text(encoding='utf-8') if path.exists() else '# Mirai S — аудит и проверка 2026-10-13\n'
    marker='\n## Автоматический итог проверки'
    if marker in text: text=text.split(marker)[0]
    path.write_text(text+'\n'.join(lines)+'\n',encoding='utf-8')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--capacity-pid',type=int,required=True)
    ap.add_argument('--capacity',type=pathlib.Path,required=True); ap.add_argument('--performance',type=pathlib.Path,required=True)
    a=ap.parse_args(); cap=a.capacity.resolve(); perf=a.performance.resolve(); status_path=cap/'pipeline_status.json'
    state={'status':'capacity_running','capacity_pid':a.capacity_pid,'controller_pid':__import__('os').getpid(),
           'started_utc':datetime.now(timezone.utc).isoformat(),'capacity':str(cap),'performance':str(perf),
           'queued':['baseline_none','pure_MTP_n3','hybrid_n4','strict_saved_response_verification','final_report']}
    write(cap/'runtime_dll_manifest.json',{p.name:digest(p) for p in sorted((ADA/'bin').glob('*.dll'))})
    write(status_path,state)
    while alive(a.capacity_pid):
        state['heartbeat_utc']=datetime.now(timezone.utc).isoformat(); write(status_path,state); time.sleep(10)
    results_path=cap/'results.json'
    result=json.loads(results_path.read_text(encoding='utf-8')) if results_path.exists() else {'status':'aborted'}
    state['capacity_execution_status']=result.get('status')
    strict_checks(cap)
    if result.get('status')!='completed':
        state['status']='capacity_failed_controls_skipped'; state['error']=result.get('error')
    else:
        state['status']='performance_running'; write(status_path,state)
        with (cap/'performance_worker.log').open('wb') as f:
            proc=subprocess.Popen([sys.executable,'-u',str(ROOT/'scripts/mirai_validation_20261013.py'),
                                   '--phase','performance','--output',str(perf)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            state['performance_pid']=proc.pid; write(status_path,state)
            while proc.poll() is None:
                state['heartbeat_utc']=datetime.now(timezone.utc).isoformat(); write(status_path,state); time.sleep(10)
        state['performance_exit_code']=proc.returncode
        state['status']='completed' if proc.returncode==0 else 'performance_failed'
    state['finished_utc']=datetime.now(timezone.utc).isoformat()
    report(state,cap,perf); write(status_path,state)
    print(json.dumps({'status':state['status'],'output':str(status_path)},ensure_ascii=False),flush=True)

if __name__=='__main__': main()
