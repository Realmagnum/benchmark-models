"""Run the existing Mirai quality smoke without executing generated code.

Filter the gateway's advertised models to the explicit model ID. Preserve chat
responses and verdicts; the saved model-list response is intentionally filtered.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument('--base-url', required=True)
parser.add_argument('--model-id', required=True)
parser.add_argument('--output-dir', required=True)
parser.add_argument('--only', nargs='*')
args = parser.parse_args()
source = Path(__file__).resolve().parents[2] / 'scripts' / 'mirai_validation_quality.py'
spec = importlib.util.spec_from_file_location('mirai_validation_quality', source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
original_cases = module._cases
cases = [case for case in original_cases() if case['kind'] != 'code'
         and (not args.only or case['name'] in args.only)]
if not cases or (args.only and set(args.only) != {case['name'] for case in cases}):
    parser.error('unknown or empty selection of non-code cases')
module._cases = lambda: iter(cases)
original_open = urllib.request.urlopen
class FilteredResponse:
    def __init__(self, response):
        self.response = response
        self.status = response.status
        self.headers = response.headers
    def __enter__(self): return self
    def __exit__(self, *exc): self.response.close()
    def read(self):
        value = json.loads(self.response.read())
        value['data'] = [item for item in value.get('data', []) if item.get('id') == args.model_id]
        return json.dumps(value).encode('utf-8')
def filtered_open(request, *pos, **kwargs):
    url = request.full_url if hasattr(request, 'full_url') else request
    response = original_open(request, *pos, **kwargs)
    return FilteredResponse(response) if str(url).rstrip('/').endswith('/v1/models') else response
module.urllib.request.urlopen = filtered_open
result = module.run(args.base_url, args.output_dir)
sys.exit(0 if result['all_passed'] else 1)
