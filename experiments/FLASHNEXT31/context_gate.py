import argparse
import json
import pathlib
import re
import sys
import time
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument('--control', type=pathlib.Path, required=True)
parser.add_argument('--tokenizer', type=pathlib.Path, required=True)
parser.add_argument('--out', type=pathlib.Path, required=True)
parser.add_argument('--port', type=int, default=18185)
parser.add_argument('--model', default='qwen3.8-flash-next-unsloth-ud-iq3_xxs')
parser.add_argument('--depths', type=int, nargs='+', default=[8000, 64000, 128000, 150000, 180000, 200000, 250000, 250000, 250000])
args = parser.parse_args()
sys.path.insert(0, str(args.control / 'tools'))
from strata_tokenizer import Tokenizer

def read(name):
    return (args.tokenizer / name).read_text(encoding='utf-8')

vocab = json.loads(read('vocab.json'))
config = json.loads(read('tokenizer.json'))
tokenizer = Tokenizer(sorted(vocab, key=vocab.get), read('merges.txt').split('\n'),
                      json.loads(read('token_type.json')), config.get('pre') or 'qwen35',
                      config.get('special_ids') or None)
args.out.mkdir(parents=True, exist_ok=False)
for index, depth in enumerate(args.depths):
    keys = [str(17003 + index * 1031 + slot * 983) for slot in range(5)]
    target = [depth * percent // 100 for percent in (5, 25, 50, 75, 95, 100)]
    parts = []
    count = 0
    for slot, position in enumerate(target):
        line = f'Archive {index} section {slot}: lamps, shelves, and empty folders were counted.\n'
        step = len(tokenizer.encode(line))
        copies = max(0, (position - count - (128 if slot == 5 else 0)) // step)
        parts.append(line * copies)
        count += copies * step
        if slot < 5:
            marker = f'\nReference K{slot} is {keys[slot]}.\n'
            parts.append(marker)
            count += len(tokenizer.encode(marker))
    parts.append('\nReturn the five exact reference numbers K0 to K4 as a JSON array of integers. Output only the array.')
    prompt = ''.join(parts)
    request = dict(model=args.model, messages=[dict(role='user', content=prompt)],
                   temperature=0, max_tokens=512, stream=True, stream_options={'include_usage': True},
                   cache_prompt=False, chat_template_kwargs={'enable_thinking': False})
    prefix = args.out / f'{index:02d}-{depth}'
    prefix.with_suffix('.request.json').write_text(json.dumps(request), encoding='utf-8')
    start = time.perf_counter()
    first = None
    finish = usage = timings = None
    done = False
    answer = ''
    print(f'Starting {depth} input tokens', flush=True)
    req = urllib.request.Request(f'http://127.0.0.1:{args.port}/v1/chat/completions',
                                 data=json.dumps(request).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=3600) as response, prefix.with_suffix('.sse').open('wb') as raw:
        for line in response:
            raw.write(line)
            if not line.startswith(b'data: '):
                continue
            data = line[6:].strip()
            if data == b'[DONE]':
                done = True
                break
            event = json.loads(data)
            if event.get('error'):
                raise RuntimeError(event['error'])
            usage = event.get('usage') or usage
            timings = event.get('timings') or timings
            for choice in event.get('choices', []):
                text = choice.get('delta', {}).get('content') or ''
                if text and first is None:
                    first = time.perf_counter() - start
                answer += text
                finish = choice.get('finish_reason') or finish
    actual = (usage or {}).get('prompt_tokens', 0)
    ok = done and finish == 'stop' and abs(actual - depth) <= 512 and re.findall(r'\d+', answer) == keys
    record = dict(depth=depth, actual=actual, expected=keys, answer=answer, finish=finish, done=done,
                  usage=usage, timings=timings, ttft=first, elapsed=time.perf_counter()-start, passed=ok)
    prefix.with_suffix('.result.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    print(json.dumps(record), flush=True)
    if not ok:
        sys.exit(1)
