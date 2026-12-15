"""Make an untrained balanced Qwen4 40x256 Strata expert profile."""
import argparse
import struct
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('output', type=Path)
a=p.parse_args()
if a.output.exists():
    raise SystemExit('Refusing to overwrite an existing profile')
nl, ne = 40, 256
ranked=[(layer, expert) for expert in range(ne) for layer in range(nl)]
rank={pair: index for index, pair in enumerate(ranked)}
a.output.parent.mkdir(parents=True,exist_ok=True)
with a.output.open('xb') as f:
    f.write(b'STRP'+struct.pack('<5I',1,nl,ne,len(ranked),len(ranked)))
    for layer,expert in ranked:
        f.write(struct.pack('<HH',layer,expert))
    for layer in range(nl):
        f.write(struct.pack('<256i',*(rank[layer,e] for e in range(ne))))
print(f'Wrote {len(ranked)} ranked pairs: {a.output}; balanced, not trace-trained')
