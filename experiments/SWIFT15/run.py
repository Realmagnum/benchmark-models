"""Sequential SSE benchmark through llama-swap; explicit model ID, native tokenizer, raw evidence."""
import argparse
import datetime
import json
import pathlib
import random
import re
import statistics
import sys
import time
import urllib.request

STRATA = pathlib.Path('D:/AI/projects/Strata')
sys.path.insert(0, str(STRATA / 'tools'))
sys.path.insert(0, str(STRATA))

class Bench:
    def __init__(self, args):
        self.a = args
        self.out = pathlib.Path(args.out)
        self.out.mkdir(parents=True, exist_ok=False)
        self.rows = []
        self.tok = None
        if args.tokenizer:
            from strata_tokenizer import Tokenizer
            from serve.frontend import ChatTemplate
            p = pathlib.Path(args.tokenizer)
            vocab = json.loads((p / 'vocab.json').read_text(encoding='utf-8'))
            tokens = [None] * len(vocab)
            for token, index in vocab.items():
                tokens[index] = token
            self.tok = Tokenizer(tokens, (p / 'merges.txt').read_text(encoding='utf-8').split('\n'), json.loads((p / 'token_type.json').read_text()))
            self.template = ChatTemplate(p / 'chat_template.jinja')

    def ask(self, case, messages, limit=256, thinking=False, tools=None):
        body = {'model': self.a.model, 'messages': messages, 'stream': True,
                'stream_options': {'include_usage': True}, 'max_tokens': limit,
                'temperature': 0, 'seed': self.a.seed,
                'chat_template_kwargs': {'enable_thinking': thinking}}
        if not thinking:
            body['reasoning_effort'] = 'none'
        if tools:
            body['tools'] = tools
        (self.out / (case + '.request.json')).write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding='utf-8')
        row = {'case': case, 'model': self.a.model, 'start_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'ttft_reasoning_s': None, 'ttft_content_s': None, 'done': False, 'finish_reason': None,
               'content': '', 'reasoning': '', 'tool_calls': {}, 'usage': None, 'timings': None}
        if self.tok:
            row['local_prompt_tokens'] = len(self.tok.encode(self.template.render(messages, enable_thinking=thinking), parse_special=True)) if not tools else None
        req = urllib.request.Request(self.a.url.rstrip('/') + '/v1/chat/completions', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        begin = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=self.a.timeout) as response, (self.out / (case + '.sse')).open('wb') as rawfile:
                for raw in response:
                    rawfile.write(raw)
                    rawfile.flush()
                    if time.perf_counter() - begin > self.a.deadline:
                        raise TimeoutError('Total wall-clock deadline exceeded')
                    line = raw.decode('utf-8').strip()
                    if not line.startswith('data:'):
                        continue
                    data = line[5:].strip()
                    if data == '[DONE]':
                        row['done'] = True
                        break
                    value = json.loads(data)
                    if value.get('error'):
                        raise RuntimeError(str(value['error']))
                    if value.get('usage'):
                        row['usage'] = value['usage']
                    if value.get('timings'):
                        row['timings'] = value['timings']
                    for choice in value.get('choices', []):
                        delta = choice.get('delta') or {}
                        if delta.get('reasoning_content'):
                            if row['ttft_reasoning_s'] is None:
                                row['ttft_reasoning_s'] = time.perf_counter() - begin
                            row['reasoning'] += delta['reasoning_content']
                        if delta.get('content'):
                            if row['ttft_content_s'] is None:
                                row['ttft_content_s'] = time.perf_counter() - begin
                            row['content'] += delta['content']
                        for call in delta.get('tool_calls', []):
                            old = row['tool_calls'].setdefault(call.get('index', 0), {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                            old['id'] = call.get('id') or old['id']
                            for key in ('name', 'arguments'):
                                old['function'][key] += (call.get('function') or {}).get(key, '')
                        row['finish_reason'] = choice.get('finish_reason') or row['finish_reason']
        except Exception as error:
            row['error'] = type(error).__name__ + ': ' + str(error)[:500]
        row['wall_s'] = time.perf_counter() - begin
        row['transport_ok'] = row['done'] and bool(row['finish_reason']) and 'error' not in row
        row['completed'] = row['transport_ok'] and row['finish_reason'] != 'length'
        row['tool_calls'] = list(row['tool_calls'].values())
        self.rows.append(row)
        self.save()
        print(json.dumps({k: row[k] for k in ['case', 'wall_s', 'usage', 'timings', 'finish_reason', 'transport_ok']}, ensure_ascii=False), flush=True)
        if not row['transport_ok']:
            raise RuntimeError('SSE/HTTP gate failed: ' + str(row.get('error', row['case'])))
        return row

    def save(self):
        (self.out / 'results.json').write_text(json.dumps(self.rows, ensure_ascii=False, indent=2), encoding='utf-8')

    def check(self, row, ok):
        row['correct'] = bool(ok) and row['completed']
        self.save()
        if not row['correct']:
            raise RuntimeError('Correctness gate failed: ' + row['case'])

    def smoke(self):
        r = self.ask('arithmetic', [{'role': 'user', 'content': '17 + 25? Reply only with the number.'}], 64)
        self.check(r, r['content'].strip() == '42')
        r = self.ask('russian', [{'role': 'user', 'content': 'Ответь по-русски одним предложением: зачем нужен резервный источник питания?'}], 128)
        self.check(r, len(re.findall('[а-яА-Я]', r['content'])) > 20)
        r = self.ask('json', [{'role': 'user', 'content': 'Return only a JSON object with sum equal to integer 42 and ok equal to boolean true.'}], 128)
        try:
            obj = json.loads(r['content'])
            ok = type(obj.get('sum')) is int and obj['sum'] == 42 and obj.get('ok') is True
        except Exception:
            ok = False
        self.check(r, ok)
        tools = [{'type': 'function', 'function': {'name': 'lookup_stock', 'description': 'Read inventory quantity for a product.', 'parameters': {'type': 'object', 'properties': {'sku': {'type': 'string'}}, 'required': ['sku']}}}]
        msgs = [{'role': 'user', 'content': 'Call lookup_stock with sku CAM-42. Do not guess inventory. After receiving the tool result, report only the quantity as a number.'}]
        r = self.ask('tool_call', msgs, 256, tools=tools)
        calls = r['tool_calls']
        ok = len(calls) == 1 and calls[0]['function']['name'] == 'lookup_stock' and json.loads(calls[0]['function']['arguments']) == {'sku': 'CAM-42'}
        self.check(r, ok)
        msgs += [{'role': 'assistant', 'content': r['content'] or None, 'tool_calls': calls}, {'role': 'tool', 'tool_call_id': calls[0]['id'], 'content': '{"sku":"CAM-42","quantity":17}'}]
        r = self.ask('tool_final', msgs, 128, tools=tools)
        self.check(r, r['content'].strip() == '17')

    def performance(self):
        for i in range(self.a.repeats):
            self.ask(f'decode-{i}', [{'role': 'user', 'content': f'Run {i}: Explain how a write-ahead log and checkpoints support database crash recovery. Use about 350 words and cover transaction atomicity, durability and partial records.'}], 512)

    def context(self):
        if not self.tok:
            raise RuntimeError('--tokenizer is required')
        rng = random.Random(self.a.seed)
        words = ['amber', 'cobalt', 'harbor', 'juniper', 'quartz', 'willow', 'copper', 'falcon', 'meadow', 'velvet']
        for length in self.a.lengths:
            filler = '\n'.join(f'Archive record {i}: ' + ' '.join(rng.choices(words, k=14)) + '.' for i in range(length // 6))
            ids = self.tok.encode(filler)[:length - 180]
            parts = [self.tok.decode(ids[:len(ids)//10]), self.tok.decode(ids[len(ids)//10:len(ids)//2]), self.tok.decode(ids[len(ids)//2:len(ids)*9//10]), self.tok.decode(ids[len(ids)*9//10:])]
            prompt = 'Read the archive and retrieve the three designated codes. Ignore ordinary archive records.\n' + parts[0] + '\nDesignated NORTH code: K7M2-P9Q4.\n' + parts[1] + '\nDesignated CENTRAL code: R8V3-J6X5.\n' + parts[2] + '\nDesignated SOUTH code: T4B9-N2W8.\n' + parts[3] + '\nReturn only the NORTH, CENTRAL, SOUTH codes in that order, separated by commas.'
            for repeat in range(self.a.repeats):
                r = self.ask(f'context-{length}-{repeat}', [{'role': 'user', 'content': prompt}], 128)
                self.check(r, all(code in r['content'] for code in ['K7M2-P9Q4', 'R8V3-J6X5', 'T4B9-N2W8']))
                r['target_input_tokens'] = length
                self.save()

    def reasoning(self):
        cases = [('remainder', 'What is the remainder when 7^123 is divided by 100? Give the final answer as a single integer.', '43'),
                 ('permutations', 'How many distinct arrangements of the letters in BANANA have no two A letters adjacent? Give the final answer as a single integer.', '12'),
                 ('probability', 'A fair six-sided die is rolled twice. Given that the sum is 8, what is the probability at least one die is 6? Give only a reduced fraction.', '2/5')]
        for name, prompt, expected in cases:
            r = self.ask('reasoning-' + name, [{'role': 'user', 'content': prompt}], 32768, thinking=True)
            r['expected'] = expected
            r['correct'] = r['completed'] and r['content'].strip() == expected
            self.save()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--url', default='http://127.0.0.1:9292')
    p.add_argument('--model', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--tokenizer')
    p.add_argument('--phase', choices=['smoke', 'performance', 'context', 'reasoning'], required=True)
    p.add_argument('--lengths', nargs='+', type=int, default=[8000, 32000, 60000])
    p.add_argument('--repeats', type=int, default=3)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--timeout', type=float, default=1800)
    p.add_argument('--deadline', type=float, default=3600)
    a = p.parse_args()
    if a.model == 'assistant':
        p.error('Use an explicit model ID')
    b = Bench(a)
    getattr(b, a.phase)()

if __name__ == '__main__':
    main()
