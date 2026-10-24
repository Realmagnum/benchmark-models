#!/usr/bin/env python3
"""Deterministic Mirai API smoke, not C19's full quality suites.

No server/GPU management. Writes requests, unmodified HTTP bodies, case verdicts,
and summary incrementally. Generated code runs in an isolated Python subprocess
with a timeout and restricted builtins; this is NOT an OS security sandbox.
Only run against the trusted local model. Stdlib only, Python >= 3.9.
"""
import argparse
import ast
import builtins
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def _save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _same(actual, expected):
    """Exact JSON value including bool/int distinctions and extra object keys."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_same(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(_same(a, b) for a, b in zip(actual, expected))
    return actual == expected


def _schema(value):
    if isinstance(value, dict):
        return {"type": "object", "properties": {k: _schema(v) for k, v in value.items()},
                "required": list(value), "additionalProperties": False}
    if isinstance(value, list):
        return {"type": "array", "items": _schema(value[0])}
    return {"type": {str: "string", bool: "boolean", int: "integer", float: "number", type(None): "null"}[type(value)]}


def _tool(name, args):
    return {"type": "function", "function": {"name": name,
            "description": "Test function " + name, "strict": True, "parameters": _schema(args)}}


# Unit checks include boundaries, order, duplicates, Unicode and invalid input.
CODE_TASKS = [
    ("merge_ranges", "Implement merge_ranges(ranges). Input is a list of (start,end) integer pairs, start <= end. "
     "Return a sorted list of tuple ranges merging overlap AND touching endpoints. Do not modify input. "
     "Empty input returns []. Reversed pairs raise ValueError. Python code only.",
     """assert merge_ranges([]) == []
assert merge_ranges([(5,7),(1,3),(3,5),(12,12)]) == [(1,7),(12,12)]
assert merge_ranges([(2,8),(3,4),(2,8)]) == [(2,8)]
assert merge_ranges([(-5,-2),(-1,1)]) == [(-5,-2),(-1,1)]
source = [(8,9),(1,2)]
assert merge_ranges(source) == [(1,2),(8,9)] and source == [(8,9),(1,2)]
try:
    merge_ranges([(3,1)])
except ValueError:
    pass
else:
    raise AssertionError('reversed range must fail')
"""),
    ("stable_counts", "Implement stable_counts(values) for a list of strings. Return a list of (value,count) tuples "
     "in order of FIRST occurrence, case-sensitive, preserving empty strings and Unicode. Do not modify input. "
     "Use O(n) time. Python code only.",
     """assert stable_counts([]) == []
assert stable_counts(['b','a','b','c','a']) == [('b',2),('a',2),('c',1)]
assert stable_counts(['','Я','я','','Я']) == [('',2),('Я',2),('я',1)]
source = ['z','z','x']
assert stable_counts(source) == [('z',2),('x',1)] and source == ['z','z','x']
assert stable_counts(['x']*10000+['y']) == [('x',10000),('y',1)]
"""),
    ("window_sums", "Implement window_sums(numbers,k). Return sums of all consecutive windows of exactly k "
     "elements. k must be a positive integer; bool, non-integer, zero, negative raise ValueError. "
     "If k exceeds length return []. Do not modify input. Use O(n) time. Python code only.",
     """assert window_sums([],1) == []
assert window_sums([1,2,3,4],2) == [3,5,7]
assert window_sums([-2,0,5,-3],3) == [3,2]
assert window_sums([4,7],1) == [4,7]
assert window_sums([4,7],2) == [11]
assert window_sums([4,7],3) == []
source = [1,2,3]
assert window_sums(source,2) == [3,5] and source == [1,2,3]
for invalid in [0,-1,True,1.5,'2']:
    try:
        window_sums([1,2],invalid)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid k must fail')
assert window_sums(list(range(20000)),100)[:3] == [4950,5050,5150]
"""),
]


CHILD_HARNESS = r'''
import builtins, json, sys
allowed_modules = {'math', 'collections', 'itertools', 'typing', 'functools'}
def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in allowed_modules:
        raise ImportError('module blocked: ' + name)
    return builtins.__import__(name, globals, locals, fromlist, level)
names = ['abs','all','any','bool','dict','enumerate','filter','float','frozenset',
         'int','isinstance','issubclass','len','list','map','max','min','next',
         'object','pow','range','repr','reversed','round','set','slice','sorted',
         'str','sum','tuple','type','zip','Exception','ValueError','TypeError',
         'IndexError','KeyError','AssertionError','StopIteration','__build_class__']
safe = {name:getattr(builtins,name) for name in names}
safe['__import__'] = guarded_import
scope = {'__builtins__':safe,'__name__':'candidate'}
source = open(sys.argv[1], encoding='utf-8').read()
checks = open(sys.argv[2], encoding='utf-8').read()
exec(compile(source,'candidate.py','exec'),scope)
exec(compile(checks,'checks.py','exec'),scope)
print(json.dumps({'passed': True}))
'''


def _code_check(content, directory, name):
    # Accept plain source or one Python fence, never silently extract prose/code mix.
    match = re.fullmatch(r"\s*```(?:python)?\s*\n(.*?)\n```\s*", content, re.S)
    source = match.group(1) if match else content.strip()
    tree = ast.parse(source)
    modules = {"math", "collections", "itertools", "typing", "functools"}
    blocked_names = {"open", "eval", "exec", "compile", "globals", "locals", "vars", "getattr",
                     "setattr", "delattr", "input", "breakpoint", "__import__", "exit", "quit"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(x.name not in modules for x in node.names):
            raise ValueError("generated code imports a blocked module")
        if isinstance(node, ast.ImportFrom) and (node.level or node.module not in modules):
            raise ValueError("generated code imports a blocked module")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError("generated code accesses a dunder attribute")
        if isinstance(node, ast.Name) and (node.id in blocked_names or node.id.startswith("__")):
            raise ValueError("generated code uses a blocked name")
    checks = next(x[2] for x in CODE_TASKS if x[0] == name)
    candidate = directory / (name + ".candidate.py")
    check_path = directory / (name + ".checks.py")
    harness = directory / "code_harness.py"
    candidate.write_text(source, encoding="utf-8")
    check_path.write_text(checks, encoding="utf-8")
    harness.write_text(CHILD_HARNESS, encoding="utf-8")
    begin = time.perf_counter()
    result = subprocess.run([sys.executable, "-I", "-B", str(harness), str(candidate), str(check_path)],
                            cwd=directory, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=8)
    record = {"returncode": result.returncode, "stdout": result.stdout,
              "stderr": result.stderr, "wall_seconds": time.perf_counter()-begin}
    _save(directory / (name + ".execution.json"), record)
    passed = result.returncode == 0 and json.loads(result.stdout).get("passed") is True
    return passed, record


def _cases():
    for name, expression, expected in [
        ("arithmetic_integer", "Compute 137*29-418. Return only the integer.", "3555"),
        ("arithmetic_signed", "Compute (-43)*17 + 208. Return only the integer.", "-523"),
        ("arithmetic_percent", "A 2400 ruble item has a 15 percent discount. Return only its final integer price.", "2040")]:
        yield {"name": name, "kind": "arithmetic", "prompt": expression, "expected": expected,
               "pass_condition": "complete content stripped equals the expected decimal integer"}
    for name, expected in [
        ("json_flat", {"camera":"C07", "count":3, "active":True}),
        ("json_nested", {"project":{"name":"Двор", "priority":2}, "tags":["камера","кабель"]}),
        ("json_nullable", {"owner":None, "measurements":[1.25,2.5], "confirmed":False})]:
        yield {"name":name, "kind":"json", "prompt":"Return precisely this JSON value: "+json.dumps(expected,ensure_ascii=False),
               "expected":expected, "extra":{"response_format":{"type":"json_schema","json_schema":{
                   "name":name,"strict":True,"schema":_schema(expected)}}},
               "pass_condition":"content parses as JSON and exactly matches expected keys, types and values"}
    tool_cases = [
        ("tool_sum", "add_values", {"a":17,"b":28}, "Call add_values with a=17, b=28.", False),
        ("tool_search", "search_records", {"query":"камера C07", "limit":5}, "Call search_records for query 'камера C07', limit 5.", False),
        ("tool_five_choice", "get_weather", {"city":"Москва", "unit":"celsius"},
         "Use exactly one appropriate tool to obtain weather for Москва in celsius. Do not call any other tool.", True)]
    for name, function, args, prompt, multiple in tool_cases:
        tools = [_tool(function,args)]
        if multiple:
            tools += [_tool("search_records",{"query":"sample","limit":5}),
                      _tool("add_values",{"a":1,"b":2}), _tool("get_stock_price",{"symbol":"SAMPLE"}),
                      _tool("convert_currency",{"amount":1,"from_currency":"USD","to_currency":"EUR"})]
        choice = "required" if multiple else {"type":"function","function":{"name":function}}
        yield {"name":name,"kind":"tool","prompt":prompt,"expected":{"name":function,"arguments":args},
               "extra":{"tools":tools,"tool_choice":choice,"parallel_tool_calls":False},
               "pass_condition":"exactly one function call, correct name, JSON arguments equal expected keys/types/values; finish_reason tool_calls"}
    for name, prompt, checks in CODE_TASKS:
        yield {"name":name,"kind":"code","prompt":prompt,"max_tokens":1200,
               "pass_condition":"generated function passes all persisted assertions in isolated subprocess within 8 seconds; functional correctness only, complexity not proven"}
    yield {"name":"russian_answer","kind":"russian", "prompt":
           "Ответь по-русски в 2–4 предложениях: почему число слотов и заданный размер контекста сервера сами по себе не доказывают устойчивость под нагрузкой? Упомяни одновременные запросы, память и ошибки.",
           "pass_condition":"nonempty Russian content; contains stems for simultaneous requests, memory and errors; 2-4 sentences, no reasoning-only answer. This is a language/instruction smoke heuristic, not semantic grading."}


def run(base_url, output_dir):
    """Return/save summary. base_url accepts origin or origin/v1. Existing run dirs refused."""
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "quality_summary.json").exists() or (out / "quality_cases.jsonl").exists():
        raise FileExistsError("Use a fresh output directory to preserve prior raw evidence")
    api = base_url.rstrip("/")
    if not api.endswith("/v1"):
        api += "/v1"
    cases = list(_cases())
    summary = {"started_utc":datetime.now(timezone.utc).isoformat(),"base_url":api,
               "scope":"deterministic local smoke only; not the five C19 suites or a cross-model comparison",
               "seed":7,"temperature":0.0,"enable_thinking":False,"cases":[],
               "planned_cases":len(cases),"passed":0,"failed":0,"errors":0}
    _save(out / "quality_manifest.json", cases)

    def request(name, endpoint, payload=None):
        _save(out / (name+".request.json"), {"method":"POST" if payload is not None else "GET",
              "url":api+endpoint,"body":payload})
        req = urllib.request.Request(api+endpoint, data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type":"application/json"})
        begin = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                raw = response.read()
                meta = {"status":response.status,"headers":dict(response.headers),"wall_seconds":time.perf_counter()-begin}
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            (out / (name+".response.raw")).write_bytes(raw)
            _save(out / (name+".http.json"), {"status":exc.code,"wall_seconds":time.perf_counter()-begin})
            raise
        (out / (name+".response.raw")).write_bytes(raw)
        _save(out / (name+".http.json"), meta)
        return json.loads(raw), meta

    try:
        models, metadata = request("models","/models")
        ids = [x["id"] for x in models["data"] if isinstance(x.get("id"),str) and x["id"]]
        if len(ids) != 1:
            raise ValueError("Expected exactly one served model; refusing ambiguous selection: "+repr(ids))
        summary["model"] = ids[0]
    except Exception as exc:
        summary["setup_error"] = type(exc).__name__+": "+str(exc)
        for case in cases:
            summary["cases"].append({"name":case["name"],"kind":case["kind"],"status":"error","passed":False,
                                     "error":"model discovery failed", "pass_condition":case["pass_condition"]})
        summary["errors"] = len(cases)
        summary["all_passed"] = False
        summary["finished_utc"] = datetime.now(timezone.utc).isoformat()
        _save(out / "quality_summary.json", summary)
        return summary

    for case in cases:
        result = {"name":case["name"],"kind":case["kind"],"passed":False,"status":"error",
                  "pass_condition":case["pass_condition"]}
        begin = time.perf_counter()
        try:
            payload = {"model":summary["model"],"messages":[{"role":"user","content":case["prompt"]}],
                       "seed":7,"temperature":0.0,"max_tokens":case.get("max_tokens",768),
                       "stream":False,"chat_template_kwargs":{"enable_thinking":False}}
            payload.update(case.get("extra",{}))
            response, metadata = request(case["name"],"/chat/completions",payload)
            result["http_wall_seconds"] = metadata["wall_seconds"]
            result["usage"] = response.get("usage")
            result["server_timings"] = response.get("timings")
            choices = response.get("choices")
            if not choices or len(choices) != 1:
                raise ValueError("missing or ambiguous choices")
            choice = choices[0]
            message = choice["message"]
            content = message.get("content") or ""
            if not isinstance(content,str):
                raise ValueError("content is not a string")
            finish = choice.get("finish_reason")
            result["finish_reason"] = finish
            result["content_chars"] = len(content)
            result["reasoning_chars"] = len(message.get("reasoning_content") or "")
            if case["kind"] == "tool":
                calls = message.get("tool_calls") or []
                passed = len(calls) == 1 and finish == "tool_calls"
                if passed:
                    call = calls[0]
                    function = call.get("function",{})
                    passed = (call.get("type") == "function" and function.get("name") == case["expected"]["name"]
                              and _same(json.loads(function["arguments"]),case["expected"]["arguments"]))
            else:
                if finish != "stop":
                    raise ValueError("incomplete/nonstandard completion: "+str(finish))
                if case["kind"] == "arithmetic":
                    passed = content.strip() == case["expected"]
                elif case["kind"] == "json":
                    passed = _same(json.loads(content),case["expected"])
                elif case["kind"] == "code":
                    passed, result["execution"] = _code_check(content,out,case["name"])
                else:
                    lower = content.lower()
                    sentences = [s for s in re.split(r"[.!?]+",content) if s.strip()]
                    passed = (2 <= len(sentences) <= 4 and len(re.findall(r"[А-Яа-яЁё]",content)) >= 30
                              and all(stem in lower for stem in ["одновремен","запрос","памят","ошиб"])
                              and not message.get("tool_calls"))
            result["passed"] = bool(passed)
            result["status"] = "pass" if passed else "fail"
        except Exception as exc:
            result["error"] = type(exc).__name__+": "+str(exc)
            if isinstance(exc, subprocess.TimeoutExpired):
                result["execution_timeout_seconds"] = 8
                result["partial_stdout"] = str(exc.stdout or "")
                result["partial_stderr"] = str(exc.stderr or "")
        result["total_wall_seconds"] = time.perf_counter()-begin
        summary["cases"].append(result)
        counter = {"pass":"passed","fail":"failed","error":"errors"}[result["status"]]
        summary[counter] += 1
        with (out / "quality_cases.jsonl").open("a",encoding="utf-8") as handle:
            handle.write(json.dumps(result,ensure_ascii=False)+"\n")
        _save(out / "quality_summary.json",summary)
        print(json.dumps({"case":case["name"],"status":result["status"],"seconds":round(result["total_wall_seconds"],3)},ensure_ascii=False),flush=True)
    summary["all_passed"] = summary["passed"] == len(cases)
    summary["finished_utc"] = datetime.now(timezone.utc).isoformat()
    _save(out / "quality_summary.json",summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output-dir", required=True)
    arguments = parser.parse_args()
    report = run(arguments.base_url,arguments.output_dir)
    print(json.dumps({"passed":report["passed"],"failed":report["failed"],"errors":report["errors"],"all_passed":report["all_passed"]}))
    sys.exit(0 if report["all_passed"] else 1)
