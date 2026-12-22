"""Emit known backer sites and optionally check them against retail images."""
import hashlib,sys,re,struct,yaml,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from unicorn import *
from unicorn.ppc_const import *
from unicorn.x86_const import *

out=Path(__file__).resolve().parent
title='Automatic Backer Unlock'
note='Enable local backer status, ship and song while active. Requires original assets.'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from tools.version import PATCH_VERSION
from tools.targets import PPU as ppu, read_ps3, write_ps3, identity, site
def read(path,sha):
    data=Path(path).read_bytes()
    assert hashlib.sha256(data).hexdigest()==sha, path
    return data
if not __debug__: raise SystemExit('Requires assertions')
generate = sys.argv[1:] in (['--ps3'],['--ps4'])
if generate:
    ps3,base,update = ('','-','-') if sys.argv[1]=='--ps3' else ('-','','')
elif len(sys.argv)!=4:
    raise SystemExit('Expected --ps3, --ps4 or ELF V100 V101')
else:
    ps3,base,update=sys.argv[1:]
# A dash skips the other console in a platform-only Make build.
if ps3!='-':
    p=None if generate else read_ps3(ps3)
    key=ppu if generate else identity(p)
    # Direct getters and the separate script dispatch paths, in status/ship/song order.
    sites=[0x7d87c4,0x7d8740,0x7d86bc,0x7dc228,0x7dc310,0x7dc3f0]
    lines=['Version: 1.2','',ppu+':',f'  "{title}":','    Games:','      "Amplitude":','        NPUB31810: [ All ]','    Author: "DanTheMan827"',f'    Notes: "{note}"',f'    Patch Version: {PATCH_VERSION}','    Patch:']
    for i,a in enumerate(sites):
        if not generate: assert struct.unpack_from('>I',p,site(key,a)-65536)[0]==0x88630080+i%3
        lines.append(f'      - [ be32, 0x{a:08x}, 0x38600001 ]')
    y=out/'Amplitude_Backer.yml'
    write_ps3(y,'\n'.join(lines)+'\n')
    if generate: raise SystemExit(0)
    for op,a,v in yaml.safe_load(y.read_text())[key][title]['Patch']:
        u=Uc(UC_ARCH_PPC,UC_MODE_BIG_ENDIAN|UC_MODE_PPC32)
        u.mem_map(0x700000,0x100000)
        u.mem_write(a,v.to_bytes(4,'big')+p[a-65536+4:a-65536+32])
        u.emu_start(a,a+32,count=12)
        assert u.reg_read(UC_PPC_REG_PC)==a+32 and u.reg_read(UC_PPC_REG_31)==1
    print('PS3 passed')
if (base,update)==('-','-'):
    raise SystemExit(0)
versions={'01.00':(0x3f6030,'656f56e766e24bca99117a70b0c11548e9054a6a942caa23d6623856cea6d0d1'),
          '01.01':(0x3f6010,'02725f42ac93e7857be5febc9719289f0104908f03aa66c7801615ce8ea35cdc')}
# The two builds have different branch locations. Verification rediscovers
# all six independently and checks their order before running the simulations.
sites_by_version={
    '01.00':(0x4d0747,0x4d07b7,0x4d0827,0x4d1792,0x4d17e0,0x4d17f4),
    '01.01':(0x4d08b7,0x4d0927,0x4d0997,0x4d1902,0x4d1950,0x4d1964),
}
data={}
for path,(version,(delta,sha)) in zip((base,update),versions.items()):
    if generate:
        data[version]=(None,sites_by_version[version])
        continue
    b=read(path,sha)
    # Retail path already loads true into AL. Retain it at each flag comparison.
    matches=list(re.finditer(rb'\xb0\x01(?:\x48\x8b\x8d\xd8\xfe\xff\xff)?\x80[\xbb\xb9][\xf8-\xfa]\x00\x00\x00\x00\x75.',b,re.S))
    assert len(matches)==6 and [m[0][-7] for m in matches]==[248,249,250]*2
    data[version]=(b,{delta+m.end()-2:m.start()+delta for m in matches})
    assert tuple(data[version][1])==sites_by_version[version]
assert len(data)==2
for brand,file in [('shadPS4','Amplitude_Backer.xml'),('GoldHEN','CUSA02480.xml')]:
    root=ET.Element('Patch')
    ET.SubElement(ET.SubElement(root,'TitleID'),'ID').text='CUSA02480'
    for v,(b,sites4) in data.items():
        attr=dict(Title='Amplitude',Name=title,Note=note,Author='DanTheMan827',PatchVer=PATCH_VERSION,AppVer=v,AppElf='eboot.bin')
        if brand=='shadPS4':attr['isEnabled']='false'
        group=ET.SubElement(ET.SubElement(root,'Metadata',**attr),'PatchList')
        for a in sites4:ET.SubElement(group,'Line',Type='bytes',Address=f'0x{a:08x}',Value='eb')
    ET.indent(root)
    dest=out/brand/file
    dest.parent.mkdir(exist_ok=True)
    ET.ElementTree(root).write(dest,encoding='utf-8',xml_declaration=True)
    if generate: continue
    for meta in ET.parse(dest).iter('Metadata'):
        v=meta.get('AppVer')
        delta=versions[v][0]
        b,sites4=data[v]
        for i,line in enumerate(meta.iter('Line')):
            a=int(line.get('Address'),16)
            start=sites4[a]
            end=a+2+b[a+1-delta]
            assert b[end-delta:end-delta+3]==(b'\x49\x8b\x0e' if i<3 else b'\x0f\xb6\xc0')
            u=Uc(UC_ARCH_X86,UC_MODE_64)
            u.mem_map(0x400000,0x100000)
            u.mem_write(start,b[start-delta:end-delta+4])
            u.mem_write(a,bytes.fromhex(line.get('Value')))
            u.reg_write(UC_X86_REG_RBX,0x410000)
            u.reg_write(UC_X86_REG_RBP,0x420128)
            u.mem_write(0x420000,struct.pack('<Q',0x410000))
            u.emu_start(start,end,count=6)
            assert u.reg_read(UC_X86_REG_RIP)==end and u.reg_read(UC_X86_REG_AL)==1
        print(brand,v,'passed')
