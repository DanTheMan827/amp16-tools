"""Enable Amplitude's native cheat manager. No code sequences are injected."""
from pathlib import Path
import struct
import sys
import xml.etree.ElementTree as ET
import yaml
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_ARCH_X86, UC_MODE_64
from unicorn.ppc_const import UC_PPC_REG_5, UC_PPC_REG_29, UC_PPC_REG_PC
from unicorn.x86_const import UC_X86_REG_RDX, UC_X86_REG_RIP

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'core'))
from tools.version import PATCH_VERSION
from tools.targets import PPU, PPUS, BASE, identity, read_ps3, site, write_ps3

TITLE = 'Enable Cheats'
NOTE = 'Enables the built-in cheat manager at startup. Available codes depend on the installed game data.'
PPC = 0x1747a4
X86 = {'01.00':0x64b1ea,'01.01':0x64baea}
# Replace the disable_cheats boolean lookup with a zero store to its output.
# Both initialization and teardown subsequently use that same global byte.
PPC_CODE = (0x38000000,0x98050000)  # li r0,0 / stb r0,0(r5)
X86_CODE = bytes.fromhex('c602009090')  # mov byte ptr [rdx],0 / nop / nop


def emit3():
    path=ROOT/'Amplitude_Cheats.yml'
    body=f'''Version: 1.2

{PPU}:
  "{TITLE}":
    Games:
      "Amplitude":
        NPUB31810: [ All ]
    Author: "DanTheMan827"
    Notes: "{NOTE}"
    Patch Version: {PATCH_VERSION}
    Patch:
'''
    for i,w in enumerate(PPC_CODE):
        body+=f'      - [ be32, 0x{PPC+i*4:08x}, 0x{w:08x} ]\n'
    write_ps3(path,body)
    return yaml.safe_load(path.read_text())


def emit4():
    result={}
    for brand in ('shadPS4','GoldHEN'):
        root=ET.fromstring('<Patch><TitleID><ID>CUSA02480</ID></TitleID></Patch>')
        for version,addr in X86.items():
            meta=ET.SubElement(root,'Metadata',Title='Amplitude',Name=TITLE,Note=NOTE,
                Author='DanTheMan827',PatchVer=PATCH_VERSION,AppVer=version,AppElf='eboot.bin')
            if brand=='shadPS4':
                meta.set('isEnabled','false')
            ET.SubElement(ET.SubElement(meta,'PatchList'),'Line',Type='bytes',
                          Address=f'0x{addr:08x}',Value=X86_CODE.hex())
        ET.indent(root)
        path=ROOT/brand/'cheats.xml'
        path.parent.mkdir(exist_ok=True)
        ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
        result[brand]=ET.parse(path)
    return result


def test3(doc,key,raw=None):
    rows=doc[key][TITLE]['Patch']
    addr=site(key,PPC)
    assert [a for _,a,_ in rows]==[addr,addr+4]
    code=b''.join(struct.pack('>I',v) for _,_,v in rows)
    tail=bytes.fromhex('887d0ca02c03000040820110')
    if raw is not None:
        pos=addr-65536
        call='48356b19' if key==BASE else '48356b41'
        assert raw[pos-8:pos+8].hex()=='30bd0ca038c00001'+call+'60000000'
        assert raw[pos+8:pos+20]==tail
        tag=0xd20000+struct.unpack_from('>h',raw,pos-30)[0]
        assert raw[tag:tag+15]==b'disable_cheats\0'
    for initial in (0,1):
        u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
        u.mem_map(addr&~4095,4096)
        u.mem_map(0xe90000,65536)
        u.mem_write(addr,code+tail)
        u.mem_write(0xe90c9f,bytes([42,initial,43]))
        u.reg_write(UC_PPC_REG_5,0xe90ca0)
        u.reg_write(UC_PPC_REG_29,0xe90000)
        u.emu_start(addr,addr+20,count=5)
        assert u.reg_read(UC_PPC_REG_PC)==addr+20
        assert u.mem_read(0xe90c9f,3)==bytes([42,0,43])


def test4(tree,v,raw=None):
    from tools.ps4 import VERS
    delta=VERS[v][0]
    line=tree.find(f"Metadata[@AppVer='{v}']/PatchList/Line")
    addr=int(line.get('Address'),16)
    assert addr==X86[v]
    code=bytes.fromhex(line.get('Value'))
    flag=0x19cb6c0 if v=='01.00' else 0x19cf740
    tail=b'\x80\x3d'+struct.pack('<i',flag-addr-12)+bytes.fromhex('000f85ce000000')
    if raw is not None:
        pos=addr-delta
        tag=pos-28+struct.unpack_from('<i',raw,pos-32)[0]
        assert raw[tag:tag+15]==b'disable_cheats\0'
        assert raw[pos-15:pos-12]==bytes.fromhex('488d15')
        assert addr-8+struct.unpack_from('<i',raw,pos-12)[0]==flag
        assert raw[pos:pos+5].hex()==('e8a1912e00' if v=='01.00' else 'e801952e00')
        assert raw[pos+5:pos+18]==tail
    for initial in (0,1):
        u=Uc(UC_ARCH_X86,UC_MODE_64)
        u.mem_map(addr&~4095,4096)
        u.mem_map(flag&~4095,4096)
        u.mem_write(flag-1,bytes([42,initial,43]))
        u.mem_write(addr,code+tail)
        u.reg_write(UC_X86_REG_RDX,flag)
        u.emu_start(addr,addr+18,count=5)
        assert u.reg_read(UC_X86_REG_RIP)==addr+18
        assert u.mem_read(flag-1,3)==bytes([42,0,43])


if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable Python assertions')
    args=sys.argv[1:]
    if args[0]=='--ps3':
        doc=emit3()
        for key in PPUS:test3(doc,key)
        if len(args)>1:
            data=read_ps3(args[1])
            test3(doc,identity(data),data)
    elif args[0]=='--ps4':
        assert len(args) in (1,3)
        for tree in emit4().values():
            for i,v in enumerate(X86):
                test4(tree,v,Path(args[i+1]).read_bytes() if len(args)>1 else None)
    else:raise SystemExit('Expected --ps3 or --ps4')
    print('Enable Cheats',args[0],'startup flag and branch OK')
