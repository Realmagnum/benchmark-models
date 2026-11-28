"""Summarize raw finals output without treating truncated code as a quality pass."""
import ast
import json
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
for arm in sorted(path for path in root.iterdir() if path.is_dir()):
    for result_file in sorted(arm.glob('[0-9].json')):
        result = json.loads(result_file.read_text())
        fragments = []
        done = False
        for line in result_file.with_suffix('.sse').read_bytes().splitlines():
            if not line.startswith(b'data: '):
                continue
            payload = line[6:].strip()
            if payload == b'[DONE]':
                done = True
                continue
            for choice in json.loads(payload).get('choices', []):
                fragments.append(choice.get('delta', {}).get('content') or '')
        answer = ''.join(fragments).strip()
        request_file = result_file.with_suffix('.request.json')
        request = json.loads(request_file.read_text())
        if result['case'].endswith(('retrieval', 'linked')):
            expected = re.findall(r'Reference K\d is (\d+)\.', request['messages'][0]['content'])
            if result['case'].endswith('linked') and len(expected) == 5:
                expected = [expected[i] for i in (0, 2, 4, 1, 3)]
            check = (len(expected) == 5 and re.findall(r'\d+', answer) == expected
                     and result['finish'] == 'stop' and done)
            quality = 'retrieval-pass' if check else 'retrieval-fail'
        elif result['finish'] == 'length':
            quality = 'output-cap'
        else:
            code = re.sub(r'^\x60\x60\x60(?:python)?\s*|\s*\x60\x60\x60$', '', answer)
            try:
                ast.parse(code)
                quality = 'syntax-pass' if code.strip() and done else 'empty-or-incomplete'
            except SyntaxError:
                quality = 'syntax-fail'
        timing = result['timings']
        print(json.dumps(dict(profile=arm.name, case=result['case'], done=done, quality=quality,
                              input=result['usage']['prompt_tokens'], output=result['usage']['completion_tokens'],
                              reused=timing.get('cache_n'), pp=timing.get('prompt_per_second'),
                              tg=timing.get('predicted_per_second'), ttft=result['ttft'],
                              finish=result['finish']), ensure_ascii=False))
