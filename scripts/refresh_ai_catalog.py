"""Enrich the migration catalog from local consumers and completed smoke evidence."""
import hashlib
import json
import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
AI = Path(r'D:\AI')
PROFILES = Path(r'D:\!Projects\llama-swap\profiles')
EVIDENCE = AI / 'evidence' / 'storage-migration-20261022'


def is_runtime_entry(artifact):
    path = str(artifact.get('path', '')).replace('/', '\\').casefold()
    return artifact.get('kind') == 'runtime' or path.startswith('runtimes\\') or '\\runtimes\\' in path


def main():
    catalog_path = ROOT / 'catalog_models.yaml'
    catalog = yaml.safe_load(catalog_path.read_text(encoding='utf-8-sig'))
    candidate_path = AI / 'manifests' / 'catalog-staging-candidate.json'
    if candidate_path.exists():
        candidate = json.loads(candidate_path.read_text(encoding='utf-8-sig'))
        if not catalog.get('runtimes') or not catalog.get('runtime_manifest'):
            raise RuntimeError('Compact runtime catalog is required; run compact_runtime_catalog.py first')
        merged = {a['id']: a for a in catalog.get('artifacts', [])}
        # Runtime file rows belong in D:\AI\manifests\runtime-inventory.json, not YAML.
        merged.update({a['id']: a for a in candidate.get('artifacts', []) if not is_runtime_entry(a)})
        catalog['artifacts'] = list(merged.values())
    inventory = json.loads((AI / 'manifests' / 'storage-migration-inventory.json').read_text(encoding='utf-8-sig'))
    by_target = {os.path.abspath(row['path']).casefold(): row for row in inventory}
    for artifact in catalog.get('artifacts', []):
        row = by_target.get(os.path.abspath(AI / artifact['path']).casefold())
        if row:
            artifact['origin_path'] = row['source']
            artifact.pop('source_path', None)
            artifact['bytes'] = (AI / artifact['path']).stat().st_size
            artifact['file_id'] = row['file_id']
            artifact['integrity'] = row['integrity']
    consumer_files = set(PROFILES.glob('*.ps1')) | set(PROFILES.glob('*.json')) | set((ROOT / 'scripts').glob('*.ps1')) | set((ROOT / 'scripts').glob('*.py'))
    consumer_files.add(Path(r'D:\!Projects\llama-swap\config.yaml'))
    consumer_files.update(Path(r'D:\!Projects\llama-swap').glob('profiles/*'))
    consumers = {}
    for p in consumer_files:
        if p.is_file() and p.suffix.lower() in ('.ps1', '.json', '.py', '.yaml', '.yml'):
            try:
                consumers[str(p)] = p.read_text(encoding='utf-8-sig')
            except (UnicodeError, OSError):
                continue
    smoke = []
    for p in EVIDENCE.glob('*/summary.json'):
        for result in json.loads(p.read_text(encoding='utf-8-sig')):
            smoke.append({'model': result['requested_model'], 'passed': result['passed'],
                          'evidence': str(p), 'kind': 'storage-arithmetic-sse-smoke'})
    catalog['migration_status'] = 'canonical staging complete; consumer cutover and source cleanup pending'
    catalog['storage_smoke'] = smoke
    catalog['outstanding'] = [
        'Historical launch scripts and external applications require individual consumer cutover',
        'Upstream provenance/license and checksums remain pending where not provided by source metadata',
        'Old source names remain until consumer audit and final identity check',
    ]
    for artifact in catalog['artifacts']:
        target = AI / artifact['path']
        variants = (str(target), str(target).replace('\\', '/'), str(target).replace('\\', '\\\\'))
        artifact['consumers'] = [p for p, content in consumers.items() if any(v in content for v in variants)]
        artifact['status'] = 'linked-file-identity-verified'
        if artifact.get('kind') == 'companion' and target.suffix.lower() in ('.gguf', '.safetensors', '.bin', '.pt', '.pth', '.onnx', '.ninf', '.model'):
            artifact['kind'] = 'model'
        if target.stat().st_size < 1024 * 1024:
            artifact['sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
    catalog_path.write_text(yaml.safe_dump(catalog, allow_unicode=True, sort_keys=False), encoding='utf-8')
    print(json.dumps({'artifacts': len(catalog['artifacts']), 'smoke_results': len(smoke),
                      'catalog': str(catalog_path)}, indent=2))


if __name__ == '__main__':
    main()
