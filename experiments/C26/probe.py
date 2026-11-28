"""Sequential gateway probes; explicit execution authorizes model switching."""
import argparse,json,pathlib,time,urllib.request
p=argparse.ArgumentParser();p.add_argument('model');p.add_argument('label');p.add_argument('--lines',type=int,default=0);p.add_argument('--tokens',type=int,default=512);p.add_argument('--repeat',type=int,default=1);p.add_argument('--retrieval',action='store_true');p.add_argument('--retrieval-explain',action='store_true');p.add_argument('--output-dir',default=r'D:\AI\evidence\benchmark-models\C26\20261026');a=p.parse_args()
root=pathlib.Path(a.output_dir);root.mkdir(parents=True,exist_ok=True)
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for i in range(a.repeat):
    nonce=f'Run {a.label} {i}.\n'
    if a.retrieval_explain:
        filler='The archive entry contains ordinary reference information.\n'
        n=a.lines//2;m=a.lines*45//100
        prompt=nonce+'Record ALPHA has value CEDAR-6183.\n'+filler*n+'Record BETA has value ROBIN-4275.\n'+filler*m+'Record GAMMA has value ASPEN-9362.\n'+filler*(a.lines-n-m)+'Return a single-line JSON object with values for ALPHA, BETA, GAMMA as your first line, without markdown fences. Then explain in detail a reliable small-business backup system with failure cases and recovery verification.'
    elif a.retrieval:
        segments=['The archive entry contains ordinary reference information.\n'*(a.lines//3)]*3
        prompt=nonce+'Record ALPHA has value BIRCH-7429.\n'+segments[0]+'Record BETA has value OTTER-3816.\n'+segments[1]+'Record GAMMA has value MAPLE-9254.\n'+segments[2]+'Return a JSON object with the values for ALPHA, BETA, GAMMA. No other text.'
    else:prompt=nonce+'The archive entry contains ordinary reference information.\n'*a.lines+'Design a reliable backup system for a small business. Explain concrete steps, failure cases and recovery verification in detail.'
    body={'model':a.model,'messages':[{'role':'user','content':prompt}],'temperature':0,'seed':42,'max_tokens':a.tokens,'stream':True,'cache_prompt':False,'chat_template_kwargs':{'enable_thinking':False}}
    started=time.perf_counter();text='';timings=None;done=False;ttft=None
    try:
        req=urllib.request.Request('http://127.0.0.1:9292/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with op.open(req,timeout=1800) as r,(root/f'{a.label}-{i}.sse').open('wb') as f:
            for line in r:
                f.write(line)
                if line.startswith(b'data: [DONE]'):done=True
                elif line.startswith(b'data: '):
                    j=json.loads(line[6:]);timings=j.get('timings') or timings
                    for c in j.get('choices',[]):
                        v=c.get('delta',{}).get('content') or '';text+=v
                        if v and ttft is None:ttft=time.perf_counter()-started
        passed=None
        if a.retrieval_explain:
            try:passed=json.loads(text.splitlines()[0])=={'ALPHA':'CEDAR-6183','BETA':'ROBIN-4275','GAMMA':'ASPEN-9362'}
            except (ValueError,IndexError):passed=False
        elif a.retrieval:
            try:passed=json.loads(text)=={'ALPHA':'BIRCH-7429','BETA':'OTTER-3816','GAMMA':'MAPLE-9254'}
            except ValueError:passed=False
        result=dict(model=a.model,elapsed=time.perf_counter()-started,ttft=ttft,done=done,timings=timings,content=text,retrieval_pass=passed)
        if a.retrieval_explain:
            try:result['retrieval_values_pass']=json.JSONDecoder().raw_decode(text.lstrip())[0]=={'ALPHA':'CEDAR-6183','BETA':'ROBIN-4275','GAMMA':'ASPEN-9362'}
            except ValueError:result['retrieval_values_pass']=False
    except Exception as e:result=dict(model=a.model,error=str(e),elapsed=time.perf_counter()-started)
    (root/f'{a.label}-{i}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='content'}),flush=True)
