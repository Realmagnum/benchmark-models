"""Validate selected Unsloth modes and near-window retrieval after all queued screens."""
import csv
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

root = pathlib.Path(sys.argv[1])
repo = pathlib.Path(r'D:\!Projects\benchmark-models')
control = pathlib.Path(sys.executable).parent.parent
pid = sys.argv[2]
print('Waiting for extra sweep PID', pid, flush=True)
while any(len(row)>1 and row[1] == pid for row in csv.reader(
        subprocess.check_output(['tasklist','/FI',f'PID eq {pid}','/FO','CSV','/NH'],
                                text=True, errors='replace').splitlines())):
    time.sleep(20)
time.sleep(10)
validation = sorted(root.glob('unsloth-validation-*'))[-1]
source = validation / 'budget32-async-prefill16k'
out = root / time.strftime('unsloth-mode-confirm-%Y%m%d-%H%M%S')
out.mkdir()
cfg = json.loads((source/'config.json').read_text())
cfg['log'] = str(out/'engine.log')
config = out/'config.json'
config.write_text(json.dumps(cfg,indent=2))
base = 'http://127.0.0.1:18185'

def call(path, data=None, timeout=180):
    request=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),
                                   headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=timeout) as response:
        return json.load(response)

with (out/'server.log').open('wb') as log:
    server=subprocess.Popen([sys.executable,'-u','-m','serve.server','--engine','strata',
                             '--config',str(config),'--port','18185','--no-api-key'],
                             cwd=control,stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(240):
            if server.poll() is not None:
                raise RuntimeError('Engine ended during load')
            try:
                if call('/metrics',timeout=2).get('engine'):
                    break
            except OSError:
                time.sleep(2)
        else:
            raise TimeoutError('Engine readiness')
        results=[]
        for label,stem,override in [
            ('arithmetic-thinking','arithmetic_integer',{'chat_template_kwargs':{'enable_thinking':True},'max_tokens':2048}),
            ('tool-auto','tool_five_choice',{'tool_choice':'auto'})
        ]:
            request=json.loads((source/'quality'/f'{stem}.request.json').read_text())['body']
            request.update(override)
            response=call('/v1/chat/completions',request)
            (out/f'{label}.json').write_text(json.dumps(response,ensure_ascii=False),encoding='utf-8')
            message=response['choices'][0]['message']
            if label.startswith('arithmetic'):
                passed=(message.get('content') or '').strip()=='3555'
            else:
                calls=message.get('tool_calls') or []
                passed=len(calls)==1 and calls[0]['function']['name']=='get_weather'
                arguments=json.loads(calls[0]['function']['arguments']) if calls else {}
                passed=passed and arguments=={'city':'Москва','unit':'celsius'}
                if passed:
                    followup=dict(request)
                    followup.pop('tool_choice',None)
                    followup['messages']=request['messages']+[message,{'role':'tool','tool_call_id':calls[0]['id'],
                                                                     'content':'{"temperature_c":17,"condition":"clear"}'},
                        {'role':'user','content':'Return only the temperature as an integer.'}]
                    reply=call('/v1/chat/completions',followup)
                    (out/'tool-roundtrip.json').write_text(json.dumps(reply,ensure_ascii=False),encoding='utf-8')
                    passed=(reply['choices'][0]['message'].get('content') or '').strip()=='17'
            results.append({'case':label,'passed':passed})
            print(label,passed,flush=True)
        (out/'mode-checks.json').write_text(json.dumps(results,indent=2))
        boundary=subprocess.run([sys.executable,'-u',str(repo/'experiments/FLASHNEXT31/context_gate.py'),
                                 '--control',str(control),'--tokenizer',cfg['tokenizer'],
                                 '--model',cfg['model_name'],'--out',str(out/'boundary'),
                                 '--depths','253800','253800'])
        print('Boundary exit',boundary.returncode,flush=True)
    finally:
        subprocess.run(['taskkill.exe','/PID',str(server.pid),'/T','/F'],capture_output=True)
        server.wait(timeout=15)
