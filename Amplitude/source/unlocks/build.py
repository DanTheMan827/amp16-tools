"""Emit unlock, FPS and resolution patches with optional image-backed tests."""
from pathlib import Path
import sys,hashlib,struct,yaml
from xml.etree import ElementTree as ET
from unicorn import *
from unicorn.ppc_const import *
from unicorn.x86_const import *
if not __debug__: raise SystemExit('Requires assertions')
root=Path(__file__).resolve().parent
def image(path,sha):
    raw=Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sha,'Wrong executable '+path
    return raw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from tools.version import PATCH_VERSION
from tools.targets import PPU as ppu, read_ps3, write_ps3, identity, BASE
unlock='Unlock All Content'
note='Use the game unlock_all option at startup. Includes the local backer checks. Requires installed assets.'
fps_title='FPS Unlock'
fps_note="Disables the game's internal VSync to allow higher frame rates and potentially reduce input latency."
generate = sys.argv[1:] in (['--ps3'],['--ps4'])
if generate:
    ps3,base,update = ('','-','-') if sys.argv[1]=='--ps3' else ('-','','')
else:
    ps3,base,update=sys.argv[1:]
# A dash skips the other console in a platform-only Make build.
if ps3!='-':
    p=None if generate else bytes(65536)+read_ps3(ps3)
    key=ppu if generate else identity(p[65536:])
    shift=0x418 if key==BASE else 0
    strings=0x680 if key==BASE else 0
    def write3(name,title,description,site):
        if not generate: assert p[site-shift:site+4-shift]==bytes.fromhex('41820014')
        f=root/'RPCS3'/('Amplitude_'+name+'.yml')
        f.parent.mkdir(exist_ok=True)
        write_ps3(f,f'''Version: 1.2

{ppu}:
  "{title}":
    Games:
      "Amplitude":
        NPUB31810: [ All ]
    Author: "DanTheMan827"
    Notes: "{description}"
    Patch Version: {PATCH_VERSION}
    Patch:
      - [ be32, 0x{site:08x}, 0x60000000 ]
''')
        [(op,a,v)]=yaml.safe_load(f.read_text())[key][title]['Patch']
        assert op=='be32' and a==site-shift
        return a,v.to_bytes(4,'big')
    if not generate: assert p[0xd8d238-strings:].startswith(b'unlock_all\0') and p[0xd8d280-strings:].startswith(b'no_vsync\0')
    all3=write3('Unlock_All',unlock,note,0x7dc944)
    fps=write3('FPS_Unlock',fps_title,fps_note,0x7dc9f8)
    if generate: raise SystemExit(0)
    # Run both original decision blocks with the launch options absent, then
    # repeat with each toggle alone and together. Model the renderer pointers.
    for mask in range(4):
        u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
        u.mem_map(0x10000,0x1100000)
        for a in (0x7dc900,0x710b00,0x754900,0x3e4b00,0x753900):
            u.mem_write(a-shift,p[a-shift:a-shift+0x200])
        for i,(site,buf) in enumerate([all3,fps]):
            if mask&(1<<i):u.mem_write(site,buf)
        def put(a,v):u.mem_write(a,struct.pack('>I',v))
        def run(a,b):
            u.emu_start(a-shift,b-shift,count=30)
            assert u.reg_read(UC_PPC_REG_PC)==b-shift
        put(0x105790c,0x21000)
        put(0xe91314,0x22000)
        put(0x220ac,0x23000)
        put(0x23014,1)
        u.mem_write(0x23060,b'\1')
        run(0x7dc940,0x710bc8 if mask&1 else 0x7dc958)
        if mask&1:
            # Skip PPU64 frame saves and the separate symbol table updates.
            run(0x710bd4,0x710be4)
            run(0x710c00,0x7549b0)
        assert u.mem_read(0x21055,1)[0]==mask&1
        run(0x7539b0,0x7539b8)
        assert u.reg_read(UC_PPC_REG_3)==mask&1
        u.reg_write(UC_PPC_REG_3,0)
        u.reg_write(UC_PPC_REG_31,0)
        run(0x7dc9f4,0x7dca0c)
        u.reg_write(UC_PPC_REG_3,0x28000)
        run(0x3e4b68,0x3e4b6c)
        run(0x3e4b74,0x3e4b7c)
        run(0x3e4b84,0x3e4ba4)
        assert u.reg_read(UC_PPC_REG_28)==(0 if mask&2 else 1)
        put(0x28000+6864,u.reg_read(UC_PPC_REG_28))
        run(0x3e4bd4,0x3e4c1c)
        assert int.from_bytes(u.mem_read(0x28000+6860,4),'big')==(0 if mask&2 else 1)
    print('PS3 four combinations OK')
if (base,update)==('-','-'):
    raise SystemExit(0)
versions={
'01.00':(base,0x3f6030,0x4cb908,0x44bdd0,0x17b5370,'656f56e766e24bca99117a70b0c11548e9054a6a942caa23d6623856cea6d0d1'),
'01.01':(update,0x3f6010,0x4cba78,0x44be10,0x17b9370,'02725f42ac93e7857be5febc9719289f0104908f03aa66c7801615ce8ea35cdc')}
fps_sites={'01.00':0x4cb989,'01.01':0x4cbaf9}

def test_fps(meta, binary, delta):
    site=fps_sites[meta.get('AppVer')]
    pos=site-delta
    assert binary[pos-2:pos+2].hex()=='84c07418'
    key=pos-9+struct.unpack_from('<i',binary,pos-13)[0]
    assert binary[key:key+9]==b'no_vsync\0'
    line=meta.find('PatchList/Line')
    assert int(line.get('Address'),16)==site and meta.get('Note')==fps_note
    ptr=site+9+struct.unpack_from('<i',binary,pos+5)[0]
    for requested in (0,1):
        for active in (False,True):
            u=Uc(UC_ARCH_X86,UC_MODE_64)
            u.mem_map(0x400000,0x1800000)
            u.mem_write(site-2,binary[pos-2:pos+26])
            u.mem_write(ptr,struct.pack('<Q',0x600000))
            u.mem_write(0x600100,struct.pack('<Q',0x610000))
            u.mem_write(0x610000,b'Z'*144+b'\x01Z')
            u.reg_write(UC_X86_REG_AL,requested)
            if active:
                u.mem_write(site,bytes.fromhex(line.get('Value')))
            u.emu_start(site-2,site+26,count=12)
            assert u.reg_read(UC_X86_REG_RIP)==site+26
            assert u.mem_read(0x610000,146)==b'Z'*144+bytes([int(not (active or requested))])+b'Z'
    print(meta.get('AppVer'),'FPS Unlock flag tests passed')

for brand,name in [('shadPS4','Amplitude_Unlock_All.xml'),('GoldHEN','CUSA02480.xml')]:
    xml=ET.Element('Patch')
    ET.SubElement(ET.SubElement(xml,'TitleID'),'ID').text='CUSA02480'
    for v,(_,_,a,*_) in versions.items():
        attr=dict(Title='Amplitude',Name=unlock,Note=note,AppVer=v,PatchVer=PATCH_VERSION,AppElf='eboot.bin',Author='DanTheMan827')
        if brand=='shadPS4':attr['isEnabled']='false'
        group=ET.SubElement(ET.SubElement(xml,'Metadata',**attr),'PatchList')
        ET.SubElement(group,'Line',Type='bytes',Address=f'0x{a:08x}',Value='9090')
        attr.update(Name=fps_title,Note=fps_note)
        group=ET.SubElement(ET.SubElement(xml,'Metadata',**attr),'PatchList')
        ET.SubElement(group,'Line',Type='bytes',Address=f'0x{fps_sites[v]:08x}',Value='9090')
    out=root/brand/name
    out.parent.mkdir(exist_ok=True)
    ET.indent(xml)
    ET.ElementTree(xml).write(out,encoding='utf-8',xml_declaration=True)
    if generate: continue
    for meta in ET.parse(out).iter('Metadata'):
        v=meta.get('AppVer')
        path,delta,a,setter,flag,sha=versions[v]
        b=image(path,sha)
        if meta.get('Name')==fps_title:
            test_fps(meta,b,delta)
            continue
        assert b[a-delta-2:a-delta+2]==bytes.fromhex('84c0740f')
        line=meta.find('PatchList/Line')
        assert int(line.get('Address'),16)==a
        for patched in [False,True]:
            u=Uc(UC_ARCH_X86,UC_MODE_64)
            u.mem_map(0x400000,0x1500000)
            u.mem_write(a-2,b[a-delta-2:a-delta+17])
            u.mem_write(0x40f307,b[0x40f307-delta:0x40f32e-delta])
            u.mem_write(setter,b[setter-delta:setter-delta+11])
            ptr=a+9+struct.unpack_from('<i',b,a-delta+5)[0]
            u.mem_write(ptr,struct.pack('<Q',0x600000))
            u.reg_write(UC_X86_REG_RSP,0x610000)
            if patched:u.mem_write(a,bytes.fromhex(line.get('Value')))
            def run(start,stop):
                u.emu_start(start,stop,count=12)
                assert u.reg_read(UC_X86_REG_RIP)==stop
            run(a-2,0x40f2f0 if patched else a+17)
            if patched:
                run(0x40f307,0x40f30e)
                run(0x40f329,0x40f32e)
            assert u.mem_read(flag,1)[0]==u.mem_read(0x600081,1)[0]==patched
        print(brand,v,'OK')

# Each original five-byte call returns one config integer in EAX.
# Substitute only the value, leaving the lookup, stores and PC settings intact.
targets={'01.00':(0x8a4c61,0x8c7eb2),'01.01':(0x8a55e1,0x8cc602)}
sizes=[(h*16//9,h) for h in (720,900,1080,1440,1800,2160,2880,4320)]
for brand in ('shadPS4','GoldHEN'):
    xml=ET.Element('Patch')
    ET.SubElement(ET.SubElement(xml,'TitleID'),'ID').text='CUSA02480'
    for v,(site,copy) in targets.items():
        for w,h in sizes:
            note='Select only one resolution. Disable all to use game defaults. Restart after changing.'
            if h>=2160:note+=' Experimental. May exceed the game graphics memory budget.'
            attr=dict(Title='Amplitude',Name=f'Render Resolution - {w}x{h}',Note=note,AppVer=v,PatchVer=PATCH_VERSION,AppElf='eboot.bin',Author='DanTheMan827')
            if brand=='shadPS4':attr['isEnabled']='false'
            group=ET.SubElement(ET.SubElement(xml,'Metadata',**attr),'PatchList')
            for addr,value in [(site,w),(site+46,h)]:
                ET.SubElement(group,'Line',Type='bytes',Address=f'0x{addr:08x}',Value='b8'+struct.pack('<I',value).hex())
    # GoldHEN uses title-ID filenames. Include independent toggles in one XML.
    if brand=='GoldHEN':
        out=root/brand/'CUSA02480.xml'
        xml.extend(ET.parse(out).findall('Metadata'))
    else:out=root/brand/'Amplitude_Resolution.xml'
    ET.indent(xml)
    ET.ElementTree(xml).write(out,encoding='utf-8',xml_declaration=True)
    if generate: continue
    tree=ET.parse(out)
    for v,(site,copy) in targets.items():
        path,delta,*_,sha=versions[v]
        b=image(path,sha)
        def get(a,n):return b[a-delta:a-delta+n]
        key=site-46
        keyptr=key+7+struct.unpack('<i',get(key+3,4))[0]
        assert get(keyptr,19)==b'console_resolution\0'
        assert get(copy,14).hex()=='488b8000010000488b0048894308'
        assert get(copy+206,8).hex()=='418b7508418b550c'
        groups=[m for m in tree.iter('Metadata') if m.get('AppVer')==v and m.get('Name').startswith('Render Resolution')]
        assert len(groups)==len(sizes)
        for meta,(w,h) in zip(groups,sizes):
            u=Uc(UC_ARCH_X86,UC_MODE_64)
            u.mem_map(0x400000,0x500000)
            def run(a,n):
                u.emu_start(a,a+n,count=12)
                assert u.reg_read(UC_X86_REG_RIP)==a+n
            config=0x420000
            u.mem_write(config,b'Z'*16)
            u.reg_write(UC_X86_REG_RBX,config)
            for i,line in enumerate(meta.iter('Line')):
                a=int(line.get('Address'),16)
                assert a==site+46*i and get(a,1)==b'\xe8'
                assert get(a+5,2+i).hex()==('8903','894304')[i]
                u.mem_write(a,bytes.fromhex(line.get('Value'))+get(a+5,2+i))
                run(a,7+i)
            assert u.mem_read(config,16)==struct.pack('<II',w,h)+b'Z'*8
            # Execute the game's console config -> backbuffer -> target size transfers.
            u.mem_write(0x430100,struct.pack('<Q',config))
            u.reg_write(UC_X86_REG_RAX,0x430000)
            u.reg_write(UC_X86_REG_RBX,0x440000)
            u.reg_write(UC_X86_REG_R13,0x440000)
            for a,n in [(copy,14),(copy+206,8)]:
                u.mem_write(a,get(a,n))
                run(a,n)
            assert (u.reg_read(UC_X86_REG_ESI),u.reg_read(UC_X86_REG_EDX))==(w,h)
        print(brand,v,len(groups),'render sizes OK')
