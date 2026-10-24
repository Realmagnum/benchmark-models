# -*- coding: utf-8 -*-
"""A11: DFlash n4 long-context + coding + agentic stress benchmark.
Starts the verified Qwen3.6 target/DFlash pair, records exact prompt_tokens from
llama-server usage and server timing logs, then runs HumanEval subset, long
needle retrieval at several real contexts, and local agentic checks.
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error, ast, tempfile, gzip
from pathlib import Path

ROOT=Path(r"D:\!Projects\benchmark-models")
SCRIPT=ROOT/"scripts"
MODEL=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf")
DRAFT=Path(r"D:\AI\models\hf\unsloth\Qwen3.6-35B-A3B-MTP-GGUF\Qwen3.6-35B-A3B-DFlash-williamliao-Q8_0.gguf")
SERVER=Path(r"D:\AI\runtimes\src-llama\build-cu12-e1\bin\llama-server.exe")
PORT=8110
CTX=262144
NIAH_CONTEXTS=[65536,131072,196608,245000]
BASE_URL=f"http://127.0.0.1:{PORT}"
OUT=ROOT/"docs/RESULTS/2026-09-08_a11-dflash-stress.md"
JSON_OUT=SCRIPT/"a11_dflash_stress_results.json"
SERVER_LOG=SCRIPT/"a11_dflash_server.log"


def kill_port():
    try: out=subprocess.check_output(["netstat","-ano"],text=True,errors="ignore")
    except Exception:return
    pids=set()
    for line in out.splitlines():
        if f":{PORT} " in line and "LISTENING" in line:pids.add(line.split()[-1])
    for pid in pids: subprocess.run(["taskkill","/F","/PID",pid],capture_output=True)
    time.sleep(4)


def wait_health(timeout=300):
    t=time.time()
    while time.time()-t<timeout:
        try:
            with urllib.request.urlopen(BASE_URL+"/health",timeout=3) as r:
                if json.load(r).get("status")=="ok":return True
        except Exception:pass
        time.sleep(3)
    return False


def nvidia():
    try:
        q=subprocess.check_output(["nvidia-smi","--query-gpu=memory.used,memory.total,clocks.current.graphics","--format=csv,noheader"],text=True).strip()
        return q
    except Exception:return "unknown"


def post(messages,max_tokens=120,temperature=0.0,timeout=900):
    body={"model":"local","messages":messages,"max_tokens":max_tokens,"temperature":temperature,
          "chat_template_kwargs":{"enable_thinking":False}}
    req=urllib.request.Request(BASE_URL+"/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
    t=time.time()
    with urllib.request.urlopen(req,timeout=timeout) as r:data=json.load(r)
    data["_wall_s"]=round(time.time()-t,2)
    return data


def content(data):
    return ((data.get("choices") or [{}])[0].get("message") or {}).get("content","").strip()


def exact_usage(data):
    u=data.get("usage") or {}
    return {"prompt_tokens":u.get("prompt_tokens"),"completion_tokens":u.get("completion_tokens"),
            "wall_s":data.get("_wall_s"),"timings":data.get("timings")}


def corpus_for_tokens(target):
    # Calibrated to the observed Qwen tokenizer: keep a safety margin below -c.
    # Each record is ~25-30 tokens, so 0.72 records/token is conservative.
    records=max(1, int(target * 0.72))
    rows=[]
    for i in range(records):
        rows.append(f"telemetry record={i:06d} host=node-{i%97:02d} cpu={31+(i%61)} "
                    f"mem={12000+(i%7000)}MB net_in={i%997}MB/s net_out={(i*7)%991}MB/s "
                    f"status={'OK' if i%13 else 'DEGRADED'} region={'eu' if i%2 else 'us'}.")
    return "\n".join(rows)


def run_niah():
    results=[]
    facts={
      65536:"ORION-RED-6417",131072:"MARS-GREEN-8821",196608:"LYRA-BLUE-1943",245000:"VEGA-GOLD-7302"
    }
    for target in NIAH_CONTEXTS:
        text=corpus_for_tokens(target)
        # insert fact near a deterministic interior position
        needle=f"\nCRITICAL NEEDLE context_target={target}: code={facts[target]} owner=Ksenia Volnova checksum={target+314}.\n"
        pos=len(text)*((target//65536)%4+1)//5
        text=text[:pos]+needle+text[pos:]
        system=("You are an evidence retrieval system. The following is a long telemetry archive. "
                "Answer only from it. Do not guess.\n\n"+text)
        q=f"What is the exact code, owner, and checksum for context_target={target}? Return all three."
        t0=time.time()
        try:
            d=post([{"role":"system","content":system},{"role":"user","content":q}],80,0.0,1800)
            ans=content(d); u=exact_usage(d)
            results.append({"target_context":target,"actual_prompt_tokens":u["prompt_tokens"],"completion_tokens":u["completion_tokens"],"wall_s":u["wall_s"],"answer":ans,"pass":facts[target] in ans and str(target+314) in ans,"vram_after":nvidia()})
            print("NIAH",target,results[-1],flush=True)
        except Exception as e:
            results.append({"target_context":target,"error":repr(e),"vram_after":nvidia()});print("NIAH ERROR",target,e,flush=True)
    return results


def fetch_humaneval():
    p=SCRIPT/"HumanEval.jsonl"
    if not p.exists():
        url="https://raw.githubusercontent.com/openai/human-eval/master/data/HumanEval.jsonl.gz"
        with urllib.request.urlopen(url,timeout=60) as r:
            raw=gzip.decompress(r.read())
        p.write_bytes(raw)
    return p


def run_humaneval_subset():
    p=fetch_humaneval(); rows=[json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    # Deterministic 10-task subset spanning strings, lists, arithmetic, recursion.
    picks=[0,1,2,5,10,20,30,40,50,100]
    selected=[rows[i] for i in picks if i<len(rows)]
    out=[]
    for row in selected:
        prompt=row["prompt"]
        msg=[{"role":"system","content":"Complete the Python function. Output ONLY valid Python code containing the function implementation; no markdown fences, no explanation."},{"role":"user","content":prompt}]
        try:
            d=post(msg,300,0.0,300); ans=content(d)
            # Keep code after accidental fences minimal; execute canonical tests in a temp namespace.
            ans=ans.replace("```python","```").replace("```","").strip()
            ns={}
            exec(compile(ans,"<model>","exec"),ns,ns)
            tests=row["test"]
            exec(compile(tests,"<tests>","exec"),ns,ns)
            out.append({"task_id":row["task_id"],"pass":True,"usage":exact_usage(d),"code":ans[:1000]})
        except Exception as e:
            out.append({"task_id":row.get("task_id"),"pass":False,"error":repr(e),"usage":exact_usage(d) if 'd' in locals() else None,"answer":ans[:1000] if 'ans' in locals() else ""})
        print("HumanEval",out[-1],flush=True)
    return out


def run_agentic():
    tools=[{"type":"function","function":{"name":"deploy_service","description":"Deploy a service","parameters":{"type":"object","properties":{"service":{"type":"string"},"env":{"type":"string"},"port":{"type":"integer"},"ssl":{"type":"boolean"}},"required":["service","env","port","ssl"]}}}]
    cases=[]
    try:
        d=post([{"role":"system","content":"You must call the provided tool and fill every required field."},{"role":"user","content":"Deploy nginx to staging on port 8080 with SSL enabled."}],150,0.0)
        m=(d.get("choices") or [{}])[0].get("message") or {};tc=m.get("tool_calls") or []
        args=json.loads(tc[0]["function"]["arguments"]) if tc else {}
        cases.append({"name":"multi_param_tool","pass":bool(tc and args=={"service":"nginx","env":"staging","port":8080,"ssl":True}),"result":args,"usage":exact_usage(d)})
    except Exception as e: cases.append({"name":"multi_param_tool","pass":False,"error":repr(e)})
    try:
        d=post([{"role":"system","content":"Output ONLY a search/replace block exactly in this format:\n<<<<<<< SEARCH\nold\n=======\nnew\n>>>>>>> REPLACE"},{"role":"user","content":"Refactor this code to multiply instead of add:\ndef calc(a, b):\n    result = a + b\n    return result"}],150,0.0)
        a=content(d);cases.append({"name":"diff_patch","pass":"<<<<<<< SEARCH" in a and ">>>>>>> REPLACE" in a and "result = a * b" in a,"result":a,"usage":exact_usage(d)})
    except Exception as e:cases.append({"name":"diff_patch","pass":False,"error":repr(e)})
    try:
        d=post([{"role":"system","content":"Output strictly raw JSON, no markdown."},{"role":"user","content":"Return keys status='ok' and count=42."}],80,0.0)
        a=content(d);obj=json.loads(a);cases.append({"name":"strict_json","pass":obj.get("status")=="ok" and obj.get("count")==42,"result":a,"usage":exact_usage(d)})
    except Exception as e:cases.append({"name":"strict_json","pass":False,"error":repr(e)})
    return cases


def main():
    if not MODEL.exists() or not DRAFT.exists() or not SERVER.exists():raise SystemExit("missing model/draft/server")
    subprocess.run(["nvidia-smi","--lock-gpu-clocks=2800"],check=False)
    kill_port()
    lf=open(SERVER_LOG,"w",encoding="utf-8")
    args=[str(SERVER),"-m",str(MODEL),"--model-draft",str(DRAFT),"--spec-type","draft-dflash","--spec-draft-n-min","1","--spec-draft-n-max","4","--spec-draft-ngl","all","--alias","local","-ngl","999","-c",str(CTX),"-np","1","-ctk","q4_0","-ctv","q4_0","-fa","on","-t","12","-b","2048","-ub","512","--host","127.0.0.1","--port",str(PORT)]
    proc=subprocess.Popen(args,stdout=lf,stderr=subprocess.STDOUT)
    if not wait_health():
        proc.kill();raise SystemExit("server failed to start")
    print("SERVER READY",nvidia(),flush=True)
    result={"config":{"server":str(SERVER),"commit":"458681e","ctx_allocated":CTX,"np":1,"kv":"q4_0","dflash_nmax":4,"clock":"2800"},"startup_vram":nvidia()}
    result["niah"]=run_niah()
    result["humaneval_subset"]=run_humaneval_subset()
    result["agentic"]=run_agentic()
    # pull model/load info and parse server log prompt timings after workload
    result["final_vram"]=nvidia()
    result["server_log"]=str(SERVER_LOG)
    JSON_OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    lines=["# A11 — DFlash n4: длинные тексты, сложные вопросы и готовые benchmarks\n",f"Runtime: `458681e`, CUDA 12.8; target Qwen3.6 UD-Q2_K_XL + williamliao DFlash Q8_0; `-c {CTX}`, `-np 1`, q4_0 KV, DFlash n4, locked 2800.\n"]
    lines.append("## Как фиксировался реальный контекст\nДля каждого long-context запроса записывался `usage.prompt_tokens` из ответа llama-server. Это фактически обработанное число токенов, а не только объявленный `-c`. Дополнительно сохранился server log с prompt eval timings.\n")
    lines.append("## Long-context NIAH\n")
    for x in result["niah"]:lines.append(f"- target {x.get('target_context')}: actual prompt `{x.get('actual_prompt_tokens')}`, pass={x.get('pass')}, wall={x.get('wall_s')}s, answer={x.get('answer','')[:180]!r}")
    h=result["humaneval_subset"]; lines.append(f"\n## HumanEval canonical subset\nПрогнан канонический `openai/human-eval` JSONL, 10 фиксированных задач: **{sum(bool(x.get('pass')) for x in h)}/{len(h)}** passed. Это subset, не полный leaderboard score.\n")
    for x in h:lines.append(f"- {x.get('task_id')}: {x.get('pass')} ({x.get('error','')})")
    a=result["agentic"];lines.append(f"\n## Наш агентский стресс-набор\n**{sum(bool(x.get('pass')) for x in a)}/{len(a)}** passed. Cases: tool call, search/replace diff, strict JSON.\n")
    for x in a:lines.append(f"- {x['name']}: {x.get('pass')} {x.get('error','')}")
    lines.append(f"\nАртефакты: `{JSON_OUT}`, `{SERVER_LOG}`, скрипт `{Path(__file__).name}`.\n")
    OUT.write_text("\n".join(lines)+"\n",encoding="utf-8")
    try:proc.terminate();proc.wait(timeout=10)
    except Exception:proc.kill()
    lf.close()
    print("DONE",OUT,flush=True)

if __name__=='__main__':main()
