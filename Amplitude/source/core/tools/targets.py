"""Known Amplitude PS3 executable identities and RPCS3 patch serialization."""
from .version import PATCH_VERSION
import hashlib
import struct
from pathlib import Path

TARGETS = {
    '46b590a103d5cecec97a6bd8474b10b0de71a6747e8dc5649551694b9097a443':
        'PPU-9cff2295ee144926f6ca3d10bca94d1f70b955ce',
    '16d5ddde2dcddb2ab8cb42192eb62211b9d3b4c81f97ded79d89bd4afd243c9d':
        'PPU-a29808118bb35b2a118c252d2a536a5168444f34',
    '24b035a762033997f7381186151fb120242fff24bdb3c4ce258d7043250bcd10':
        'PPU-f47e64f348897aac071b44277cbb3f452c946816',
    '39b9a0de63ee44ded485d1196501ac4dd4dd2528de190d52baf3a488e3aa5f21':
        'PPU-0331b4910b3ef76a6e55b9b4c69ae7eaed3a79fb',
}
PPUS = tuple(TARGETS.values())
PPU = PPUS[0]
# Differences in the original and savedata-patched pair, in guest memory.
DIFF = (0x1c1113, 0x1c15b3, 0x1c1797)

def read_ps3(path):
    data = Path(path).read_bytes()
    expected = TARGETS.get(hashlib.sha256(data).hexdigest())
    if not expected:
        raise ValueError('Unsupported Amplitude PS3 ELF. Check the build before adding a target.')
    h = hashlib.sha1()
    phoff = struct.unpack_from('>Q', data, 32)[0]
    size, count = struct.unpack_from('>HH', data, 54)
    for i in range(count):
        at = phoff + i*size
        kind, flags, offset, addr, _, n, mem, _ = struct.unpack_from('>II6Q', data, at)
        h.update(data[at:at+8])
        if kind == 1 and mem:
            h.update(struct.pack('>QQ', addr, mem))
            h.update(data[offset:offset+n])
    if 'PPU-'+h.hexdigest() != expected:
        raise ValueError('Unexpected RPCS3 identifier')
    return data

BASE = PPUS[2]

def identity(data):
    return TARGETS[hashlib.sha256(data).hexdigest()]

def site(key,a):
    """Translate only the known patch sites and their engine entry points."""
    if key!=BASE:return a
    # The resolver (0x12b614), runtime resource reader (0x16a168) and the
    # loader call site (0x16a4b4) lie between known sites of the -0x3f0 range.
    if a in (0xc1610,0x12b614,0x12b7b4,0x12b7b8,0x12d440,0x12d4e0,0x16a168,0x16a4b4,0x16a4b8,
             0x1747a4,0x1747a8,0x179090,0x17d304):
        return a-0x3f0
    if a in (0x847284,0xd25e6c,0xd25e2c,0xd25dcc,0xd25eac,0xd25dec,0xd25e4c,0xd2600c):
        return a-0x678
    # The song select refresh site is in the same function as 0x7eaea0.
    if 0x196d04<=a<=0x7eaea0 or a in (0x7eaf58,0x7eaf5c):return a-0x418
    raise ValueError(hex(a))

def translate(key,rows):
    out=[]
    for op,a,value in rows:
        dest=site(key,a) if a else 0
        if a in (0x70964c,0x709724):
            value=0x48000001|((site(key,0x17d304)-dest)&0x3fffffc)
        out.append((op,dest,value))
    return out

def write_ps3(path,text,base_rows=None):
    import yaml
    header,body=text.split(PPU+':\n',1)
    meta,patch=body.split('    Patch:\n',1)
    meta=meta.split('    Patch Version:')[0].replace('        NPUB31810: [ All ]','        NPUB31810: [ All ]\n        NPEB02398: [ All ]')
    meta+=f'    Patch Version: {PATCH_VERSION}\n    Patch:\n'
    if base_rows is None:
        rows=yaml.safe_load(patch)
        assert all(op=='be32' and a for op,a,x in rows)
        base_rows=translate(BASE,rows)
    base=''
    for op,a,x in base_rows:
        value=str(x) if op=='calloc' else f'0x{x:08x}'
        base+=f'      - [ {op}, 0x{a:08x}, {value} ]\n'
    path.write_text(header+'\n'.join(key+':\n'+meta+(base if key==BASE else patch) for key in PPUS))
