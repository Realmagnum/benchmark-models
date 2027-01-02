"""EXP-014: compare two pinned HF snapshots offline; optionally verify a staged FROST3.5 pack."""
import argparse
import hashlib
import json
import struct
import sys
from collections import Counter
from pathlib import Path

from campaign import RAW, WORK, sha256_file


OLD = '92556e2207e49fdeddb5cb1892525d1bbdeb60f4'
NEW = '3ec676be6268b963138c0e74964d27db99da1f88'
HEAD = 'Qwen4-35B-A3B-FROST{}-00001-of-00002.gguf'
NGRAM = 'ngram/Qwen4-35B-A3B-ngram-IQ4_NL.gguf'
DRAFT = 'dflash2-q4_0-sel4.pack'
PROFILE = 'expert-profile-40x256.bin'
SOURCE = WORK / 'ada-main-2c2b251d6/terminal'
READER = 'e7aedd1e58474462f317726c0c0fe4a216da025176ea6fc1eb344b86a73ad1ee'
ROOT = RAW / 'EXP-014'


def coverage(path):
    raw = path.read_bytes()
    if len(raw) != 81944 or struct.unpack_from('<4s5I', raw) != (b'STRP', 1, 40, 256, 10240, 10240):
        raise ValueError('Invalid STRP header')
    pairs = list(struct.iter_unpack('<HH', raw[24:40984]))
    inverse = struct.unpack_from('<10240i', raw, 40984)
    if any(l >= 40 or e >= 256 or inverse[l * 256 + e] != i for i, (l, e) in enumerate(pairs)):
        raise ValueError('Invalid STRP pair or inverse rank')
    counts = {}
    for n in (256, 3212, 4224, 6016, 6784):
        layers = Counter(l for l, _ in pairs[:n])
        counts[str(n)] = dict(layers=len(layers), min_nonzero=min(layers.values()), max=max(layers.values()))
    return dict(sha256=hashlib.sha256(raw).hexdigest(), prefix=counts,
                layer_major=all(pair == divmod(i, 256) for i, pair in enumerate(pairs)))


def offsets(gguf, quant):
    tensors = {t.name: t for t in gguf.tensors}
    if (len(tensors) != len(gguf.tensors) or gguf.metadata['tundra.frost.profile'] != 'frost' + quant or
            gguf.metadata['tundra.frost.version'] != 1 or gguf.data_start > gguf.path.stat().st_size):
        raise ValueError('Unexpected FROST header')
    for l in range(40):
        for role in ('gate', 'up', 'down'):
            t = tensors[f'blk.{l}.ffn_{role}_exps.weight']
            down = role == 'down'
            if t.type_id != (161 if down and quant == '3.5' else 160) or t.shape != (
                    [512, 2048, 256] if down else [2048, 512, 256]):
                raise ValueError(f'Unsupported expert: {t.name}')
            yield gguf.data_start + t.offset


def check_index(index, expected):
    lines = index.read_text(encoding='utf-8').splitlines()
    if len(lines) != 41 or not lines[0].startswith('# strata native experts v3:'):
        raise ValueError('Expected single-head FROST3.5 v3 table')
    for l, line in enumerate(lines[1:]):
        row = list(map(int, line.split()))
        if row != [l, 160, 161, l * 256 * 1589248, 1589248, *expected[3*l:3*l+3]]:
            raise ValueError(f'Stale or incompatible FROST3.5 index at layer {l}')


def verify_file(path, lfs):
    if path.stat().st_size != lfs['size'] or sha256_file(path) != lfs['sha256']:
        raise ValueError(f'Wrong revision or incomplete file: {path.name}')


def audit(staged=None, revision=NEW):
    if sha256_file(SOURCE / 'tools/gguf_reader.py') != READER:
        raise ValueError('Review the GGUF reader before changing the audit')
    sys.path.insert(0, str(SOURCE / 'tools'))
    from gguf_reader import GGUFFile
    snapshots = {r: json.loads((ROOT / r / 'lfs.json').read_bytes()) for r in (OLD, NEW)}
    common = [HEAD.format('4'), NGRAM, DRAFT, PROFILE, 'mmproj-F16.gguf', 'draft_vocab_cyrillic.bin']
    if any(snapshots[OLD][k] != snapshots[NEW][k] for k in common):
        raise ValueError('Shared input changed')
    verify_file(ROOT / NEW / PROFILE, snapshots[NEW][PROFILE])
    result = dict(repo='alesha-pro/Qwen4-35B-A3B-FROST-Uncensored-GGUF', old=OLD, new=NEW,
                  raw='EXP-014/<revision>', reader_sha256=READER, prefix_bytes=16 * 1024**2,
                  shared={k: snapshots[NEW][k] for k in common}, hf=coverage(ROOT / NEW / PROFILE),
                  bundled=coverage(SOURCE / 'data/qwen4_strp_ranks.bin'), heads={})
    for quant, fname in [('3', 'frost3.prefix'), ('3.5', 'shard1.prefix')]:
        name = HEAD.format(quant)
        a, b = [GGUFFile(ROOT / r / fname) for r in (OLD, NEW)]
        if (a.tensors != b.tensors or snapshots[OLD][name]['sha256'] == snapshots[NEW][name]['sha256'] or
                any(g.path.stat().st_size != result['prefix_bytes'] for g in (a, b))):
            raise ValueError('Review source files and tensor geometry')
        old, new = [list(offsets(g, quant)) for g in (a, b)]
        item = dict(tensors=len(a.tensors), identical_descriptors=True,
                    metadata_changes=sorted(k for k in a.metadata.keys() | b.metadata.keys()
                                            if a.metadata.get(k) != b.metadata.get(k)),
                    absolute_offset_delta_bytes=dict(Counter(y-x for x, y in zip(old, new, strict=True))),
                    changed_levels={})
        for key in ('tundra.frost.codebook3', 'tundra.frost.codebook4'):
            item['changed_levels'][key] = sum(x != y for x, y in zip(a.metadata[key], b.metadata[key], strict=True))
        for label, rev, g in [('old', OLD, a), ('new', NEW, b)]:
            item[label] = dict(lfs=snapshots[rev][name], prefix_sha256=sha256_file(g.path),
                               data_start=g.data_start, method=g.metadata['tundra.frost.method'])
        result['heads'][name] = item
        if quant == '3.5':
            index = ROOT / OLD / 'native_experts.txt'
            check_index(index, old)
            result['historical_index_sha256'] = sha256_file(index)
            if staged:
                for file in (name, NGRAM, DRAFT):
                    verify_file(staged / file, snapshots[revision][file])
                peer = staged / name.replace('00001-', '00002-')
                if not peer.samefile(staged / NGRAM):
                    verify_file(peer, snapshots[revision][NGRAM])
                table = staged / 'pack-frost3.5/native_experts.txt'
                check_index(table, list(offsets(GGUFFile(staged / name), quant)))
                profile = coverage(staged / PROFILE)
                if profile not in (result['hf'], result['bundled']):
                    raise ValueError('Unreviewed expert profile')
                result['verified_inputs'] = dict(revision=revision, profile=profile['sha256'],
                                                 index=sha256_file(table))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-dir', type=Path, help='Also hash the full staged shards and check the expert index')
    parser.add_argument('--revision', choices=[OLD, NEW], default=NEW)
    args = parser.parse_args()
    print(json.dumps(audit(args.verify_dir, args.revision), indent=2))
