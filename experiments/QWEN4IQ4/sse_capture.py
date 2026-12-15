"""Capture one OpenAI chat SSE run; save raw events and structured outcome."""
import argparse
import json
from pathlib import Path
import time
import urllib.error
import urllib.request


def run(base, payload, output):
    payload = dict(payload, stream=True, stream_options={'include_usage': True})
    req = urllib.request.Request(base.rstrip('/') + '/v1/chat/completions',
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={'Content-Type': 'application/json'})
    output.mkdir(parents=True, exist_ok=False)
    t0 = time.perf_counter()
    first_delta = None
    done = False
    finish = None
    usage = None
    timings = None
    answer = []
    tool_calls = []
    error = None
    try:
        with urllib.request.urlopen(req, timeout=7200) as response, (output / 'events.sse').open('wb') as raw:
            for line in response:
                raw.write(line)
                if not line.startswith(b'data:'):
                    continue
                data = line[5:].strip()
                if data == b'[DONE]':
                    done = True
                    break
                event = json.loads(data)
                usage = event.get('usage') or usage
                timings = event.get('timings') or timings
                for choice in event.get('choices') or []:
                    finish = choice.get('finish_reason') or finish
                    delta = choice.get('delta') or {}
                    if delta and first_delta is None:
                        first_delta = time.perf_counter() - t0
                    if delta.get('content'):
                        answer.append(delta['content'])
                    for part in delta.get('tool_calls') or []:
                        idx = part.get('index', 0)
                        while len(tool_calls) <= idx:
                            tool_calls.append({'id': None, 'type': 'function',
                                               'function': {'name': '', 'arguments': ''}})
                        slot = tool_calls[idx]
                        slot['id'] = part.get('id') or slot['id']
                        fn = part.get('function') or {}
                        slot['function']['name'] += fn.get('name') or ''
                        slot['function']['arguments'] += fn.get('arguments') or ''
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read().decode('utf-8', 'replace')[:2000]
        except Exception:
            body = ''
        error = f'HTTPError {exc.code}: {body}'
    except Exception as exc:
        error = f'{type(exc).__name__}: {exc}'
    result = {'done': done, 'finish_reason': finish, 'usage': usage, 'timings': timings,
              'first_delta_s': first_delta, 'total_s': time.perf_counter() - t0,
              'answer': ''.join(answer), 'tool_calls': tool_calls, 'error': error}
    (output / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', required=True)
    p.add_argument('--payload', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    result = run(a.base, json.loads(a.payload.read_text(encoding='utf-8-sig')), a.output)
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result['done'] and result['finish_reason'] and not result['error'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
