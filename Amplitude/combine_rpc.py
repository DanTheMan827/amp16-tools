"""Make one import file from the individual Amplitude PS3 patch files."""
from pathlib import Path
import sys
import yaml
from source.core.tools.targets import PPUS

def combine(folder, out):
    blocks = {k:[] for k in PPUS}
    expected = {k:{} for k in PPUS}
    for path in sorted(folder.glob('*.yml')):
        raw = path.read_text()
        doc = yaml.safe_load(raw)
        assert doc[PPUS[0]] == doc[PPUS[1]]
        for k in PPUS:
            assert len(doc[k]) == 1 and expected[k].keys().isdisjoint(doc[k])
            expected[k].update(doc[k])
            blocks[k].append(raw.split(k+':\n',1)[1].split('\nPPU-',1)[0].rstrip())
    assert len(expected[PPUS[0]]) in (7,8)
    text='Version: 1.2\n\n'+'\n\n'.join(k+':\n'+'\n'.join(blocks[k]) for k in PPUS)+'\n'
    assert yaml.safe_load(text)=={'Version':1.2,**expected}
    out.write_text(text)

if __name__=='__main__':
    combine(Path(sys.argv[1]),Path(sys.argv[2]))
