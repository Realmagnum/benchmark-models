import json, re, urllib.request, subprocess, tempfile, os, time, ast, multiprocessing as mp, base64, zlib, pickle
from pathlib import Path
DATA=Path(r'D:\!Projects\benchmark-models\third_party\LiveCodeBench\data\code_generation_lite_test.jsonl')
OUT=Path(os.environ.get('LOCALAPPDATA','.'))/'Temp'/'bonsai_livecodebench_n1.jsonl'
URL='http://127.0.0.1:8080/v1/chat/completions'

def call_model(row):
    sys='You are an expert Python programmer. Return only a correct Python program in a single ```python code block. Do not explain.'
    fmt=('Use the provided starter code and preserve its required interface.' if row['starter_code'] else 'Read inputs from stdin, solve the problem, and write the answer to stdout.')
    user=f"### Question:\n{row['question_content']}\n\n### Format:\n{fmt}\n"
    if row['starter_code']: user+=f"```python\n{row['starter_code']}\n```\n"
    else: user+='```python\n# YOUR CODE HERE\n```\n'
    user+='\n### Answer: (use the provided format with backticks)\n'
    body={'messages':[{'role':'system','content':sys},{'role':'user','content':user}], 'temperature':0.2,'top_p':0.95,'max_tokens':2000,'stream':False,'chat_template_kwargs':{'enable_thinking':False}}
    req=urllib.request.Request(URL,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    t=time.time()
    with urllib.request.urlopen(req,timeout=900) as r:d=json.load(r)
    content=((d.get('choices') or [{}])[0].get('message') or {}).get('content','')
    return content,d.get('usage',{}),d.get('timings',{}),time.time()-t

def extract(s):
    m=re.search(r'```(?:python|py)?\s*(.*?)```',s,re.S|re.I)
    if m:return m.group(1).strip()
    s=s.strip()
    if s.startswith('```python'): s=s[len('```python'):].lstrip(' \t\r\n')
    if s.startswith('```'): s=s[3:].lstrip(' \t\r\n')
    return s.replace('```','').strip()

def norm_io(v):
    if isinstance(v,list): return '\n'.join(str(x) for x in v)
    return str(v)

def run_stdio(code, tests):
    fd,path=tempfile.mkstemp(suffix='.py',prefix='lcb_'); os.close(fd); Path(path).write_text(code,encoding='utf-8')
    try:
        for t in tests:
            inp=norm_io(t['input']); out=norm_io(t['output'])
            p=subprocess.run(['python',path],input=inp,text=True,capture_output=True,timeout=8)
            if p.returncode!=0:return False,'runtime:'+p.stderr[-300:]
            got='\n'.join(x.strip() for x in p.stdout.strip().splitlines()); exp='\n'.join(x.strip() for x in out.strip().splitlines())
            if got!=exp:return False,'wrong_answer:'+got[:200]+' != '+exp[:200]
        return True,''
    except subprocess.TimeoutExpired:return False,'timeout'
    finally:
        try:os.unlink(path)
        except:pass

def run_function(code, tests, meta):
    ns={}
    pre='from typing import *\nfrom collections import *\nimport math, itertools, functools, bisect, heapq, json, sys\n'
    try: exec(pre+'\n'+code,ns,ns)
    except Exception as e:return False,'compile:'+repr(e)
    fn=meta.get('func_name')
    if not fn:return False,'missing_function'
    obj=ns.get('Solution')() if 'Solution' in ns else ns
    try:
        for t in tests:
            raw=t['input']; lines=raw.split('\n') if isinstance(raw,str) else raw
            args=[json.loads(x) for x in lines if str(x).strip()]
            exp=json.loads(t['output']) if isinstance(t['output'],str) else t['output']
            got=getattr(obj,fn)(*args)
            if isinstance(got,tuple):got=list(got)
            if got!=exp:return False,'wrong_answer'
        return True,''
    except Exception as e:return False,'runtime:'+repr(e)

def main():
    rows=[]
    with DATA.open(encoding='utf-8') as f:
        for line in f: rows.append(json.loads(line))
    done={}
    if OUT.exists():
        for line in OUT.read_text(encoding='utf-8').splitlines():
            try:x=json.loads(line);done[x['question_id']]=x
            except:pass
    total=len(rows); passed=sum(x.get('passed',False) for x in done.values()); print('TOTAL',total,'DONE',len(done),'PASSED',passed,flush=True)
    for i,row in enumerate(rows,1):
        if row['question_id'] in done:continue
        try:
            raw,usage,timing,wall=call_model(row); code=extract(raw)
            pub=json.loads(row['public_test_cases'])
            try: priv=json.loads(row['private_test_cases'])
            except:
                raw_priv=pickle.loads(zlib.decompress(base64.b64decode(row['private_test_cases'].encode('utf-8'))))
                priv=json.loads(raw_priv) if isinstance(raw_priv,(str,bytes,bytearray)) else raw_priv
            tests=pub+priv
            meta=json.loads(row['metadata'])
            kinds={t.get('testtype') for t in tests}
            if 'functional' in kinds and 'stdin' not in kinds: ok,err=run_function(code,tests,meta)
            else: ok,err=run_stdio(code,tests)
            x={'index':i,'question_id':row['question_id'],'platform':row['platform'],'difficulty':row['difficulty'],'passed':ok,'error':err,'usage':usage,'timings':timing,'wall_s':round(wall,2),'code':code[:4000]}
        except Exception as e:x={'index':i,'question_id':row['question_id'],'passed':False,'error':repr(e)}
        with OUT.open('a',encoding='utf-8') as f:f.write(json.dumps(x,ensure_ascii=False)+'\n')
        print(json.dumps({'i':i,'id':x['question_id'],'passed':x['passed'],'error':x.get('error'),'wall':x.get('wall_s')},ensure_ascii=False),flush=True)
    vals=[json.loads(x) for x in OUT.read_text(encoding='utf-8').splitlines()]
    print('DONE',len(vals),'PASS',sum(x.get('passed',False) for x in vals),'SCORE',sum(x.get('passed',False) for x in vals)/len(vals),flush=True)
if __name__=='__main__':main()
