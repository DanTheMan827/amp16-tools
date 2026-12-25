"""Boot straight to the title screen, keeping its background intact.

At boot the shell loads ui/startup/startup.layout. Its state graph shows the
Sony and Harmonix logos, the ESRB or PEGI screen and hmx.h264, then runs
$ui goto "ui/start.layout". The patch points that first load at
ui/start.layout instead, the same layout the boot state already waits for.

While the intro plays, the shell's boot preloader requests each scene in a
fixed list with the copy_on_instance flag (PS4 0xcd7e0, PS3 0x7de760). The
title screen's background (ui/shell/organic.scene) relies on that flag:
start.layout is the only shell layout whose background does not load a
unique copy. Without the intro the title screen loads first and its
background is missing after returning from the main menu. So the patch first
queues the leading list entries, up to the background, through the same
request and flags the preloader uses, then loads the title screen.
"""
from pathlib import Path
import struct
import sys
import xml.etree.ElementTree as ET
import yaml
from unicorn import Uc, UC_ARCH_PPC, UC_MODE_PPC32, UC_MODE_BIG_ENDIAN, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.ppc_const import (UC_PPC_REG_1, UC_PPC_REG_3, UC_PPC_REG_4, UC_PPC_REG_5, UC_PPC_REG_7,
                               UC_PPC_REG_29, UC_PPC_REG_30, UC_PPC_REG_PC, UC_PPC_REG_LR)
from unicorn.x86_const import (UC_X86_REG_RBX, UC_X86_REG_RSI, UC_X86_REG_RDI, UC_X86_REG_RDX,
                               UC_X86_REG_RBP, UC_X86_REG_RSP, UC_X86_REG_RIP)

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'core'))
from tools.version import PATCH_VERSION
from tools.targets import PPU, PPUS, BASE, identity, read_ps3, site, write_ps3

TITLE = 'Skip Intro'
NOTE = 'Boots straight to the title screen, skipping the logos, rating screen and intro movie.'
STARTUP = b'ui/startup/startup.layout\0'
START = b'ui/start.layout\0'
ORGANIC = b'ui/shell/organic.scene\0'
START_SCENE = b'ui/start.scene\0'

# PS3 boot frame (0x7def4c): r29 = UI manager, r30 = r3 = &symbol at r1+0x70,
# r7 = 0xd60000, then lwz r4,-0x72d0(r5) loads the startup layout name from
# 0xea8d30. The title screen name is the slot before it. The preloader's list
# starts at 0x105cc90 with ui/shell/organic.scene and requests entries with
# 0x4bf83c(ui, &symbol, {0, 1}).
PPC = 0x7def78
PPC_RESUME = 0x7def7c
PPC_CACHE = 0x4bf83c
PPC_LIST = 0x105cc90
SLOT_STARTUP = 0xea8d30
SLOT_START = 0xea8d2c
SLOT_LIST0 = 0xea8d4c
PPC_ORIGINAL = {0x7def5c:0x38c00001, 0x7def60:0x3ce000d6, 0x7def68:0x33c10070,
                0x7def6c:0x83a418b4, 0x7def74:0x63c30000, 0x7def78:0x80858d30,
                0x7def7c:0x80a7f6a4, 0x7def80:0x90a10070, 0x7defe4:0x80848d2c,
                # preloader request: li r4,0 / li r6,1 / ... / stb r4,0x71 / stb r6,0x72 / bl cache
                0x7de800:0x38800000, 0x7de804:0x38c00001, 0x7de80c:0x30a10071,
                0x7de814:0x98810071, 0x7de81c:0x98c10072,
                # list initialiser: lis r4,0x106 / addic r31,r4,-0x3370 / lwz r4,-0x72b4(r3)
                0x7dfef4:0x3c800106, 0x7dfefc:0x33e4cc90, 0x7dff00:0x80838d4c}


def ppc_block(key):
    return [0x38000000,                 # li r0,0
            0x98010070,                 # stb r0,0x70(r1)   async request
            0x38000001,                 # li r0,1
            0x98010071,                 # stb r0,0x71(r1)   copy_on_instance
            0x7fa3eb78,                 # mr r3,r29
            0x3c800106,                 # lis r4,0x106
            0x3884cc90,                 # addi r4,r4,-0x3370  (ui/shell/organic.scene)
            0x38a10070,                 # addi r5,r1,0x70
            0x48000003|site(key,PPC_CACHE),
            0x3ce000d6,                 # lis r7,0xd6
            0x7fc3f378,                 # mr r3,r30
            0x3ca000eb,                 # lis r5,0xeb
            0x80858d2c,                 # lwz r4,-0x72d4(r5)  (ui/start.layout)
            0x48000002|site(key,PPC_RESUME)]


# PS4 boot frame: rbx = UI manager, [rbp-0x168] = empty symbol, then
# SITE lea rsi,[startup] / RESUME lea r14,[rbp-0x168] ... Goto.
# LIST holds the preloader's scene symbols: ui/start.scene, ui/shell/organic.scene, ...
X86 = {'01.00':dict(site=0xcd151,resume=0xcd158,cache=0x52b7a0,list=0x13bcb80,start=0xd1468c,
                    startup=0xd14619,init=0xd194b,preload=0xcd785),
       '01.01':dict(site=0xcd2c1,resume=0xcd2c8,cache=0x52c400,list=0x13c0b80,start=0xd152ec,
                    startup=0xd15279,init=0xd1abb,preload=0xcd8f5)}
QUEUED = 2


def cave_address(v):
    from tools.ps4 import VERS, REGIONS
    return VERS[v][4]-0x400000+REGIONS['intro'][0]


def x86_writes(v):
    s=X86[v]
    cave=cave_address(v)
    c=bytearray()
    def rel(op,target,extra=b''):
        at=cave+len(c)
        c.extend(op+struct.pack('<i',target-(at+len(op)+4+len(extra)))+extra)
    for i in range(QUEUED):
        c.extend(bytes.fromhex('66c78590feffff0001'))   # mov word [rbp-0x170],0x100
        c.extend(bytes.fromhex('4889df'))               # mov rdi,rbx
        rel(bytes.fromhex('488d35'),s['list']+8*i)      # lea rsi,[list+8*i]
        c.extend(bytes.fromhex('488d9590feffff'))       # lea rdx,[rbp-0x170]
        rel(b'\xe8',s['cache'])                         # call cache
    rel(bytes.fromhex('488d35'),s['start'])             # lea rsi,[ui/start.layout]
    rel(b'\xe9',s['resume'])
    hook=b'\xe9'+struct.pack('<i',cave-(s['site']+5))+b'\x66\x90'
    return [(s['site'],hook),(cave,bytes(c))]


def emit3():
    path=ROOT/'Amplitude_Skip_Intro.yml'
    words=ppc_block(PPU)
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
      - [ calloc, 0x{PPC:08x}, {len(words)} ]
'''+''.join(f'      - [ be32, 0, 0x{w:08x} ]\n' for w in words)
    base=[('calloc',site(BASE,PPC),len(words))]+[('be32',0,w) for w in ppc_block(BASE)]
    write_ps3(path,body,base)
    return yaml.safe_load(path.read_text())


def emit4():
    result={}
    for brand in ('shadPS4','GoldHEN'):
        root=ET.fromstring('<Patch><TitleID><ID>CUSA02480</ID></TitleID></Patch>')
        for version in X86:
            meta=ET.SubElement(root,'Metadata',Title='Amplitude',Name=TITLE,Note=NOTE,
                Author='DanTheMan827',PatchVer=PATCH_VERSION,AppVer=version,AppElf='eboot.bin')
            if brand=='shadPS4':
                meta.set('isEnabled','false')
            plist=ET.SubElement(meta,'PatchList')
            for addr,buf in x86_writes(version):
                ET.SubElement(plist,'Line',Type='bytes',Address=f'0x{addr+0x400000:08x}',Value=buf.hex())
        ET.indent(root)
        path=ROOT/brand/'intro.xml'
        path.parent.mkdir(exist_ok=True)
        ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
        result[brand]=ET.parse(path)
    return result


def test3(doc,key,raw=None):
    rows=doc[key][TITLE]['Patch']
    words=ppc_block(key)
    assert rows[0]==['calloc',site(key,PPC),len(words)]
    assert [r[2] for r in rows[1:]]==words and all(r[:2]==['be32',0] for r in rows[1:])
    # Run the block with the request stubbed and check its arguments.
    u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
    u.mem_map(0x0,0x1000000)
    u.mem_map(0x2000000,0x10000)
    u.mem_write(0x2000000,b''.join(struct.pack('>I',w) for w in words))
    cache=site(key,PPC_CACHE)
    u.mem_write(cache,struct.pack('>I',0x4e800020))   # blr
    u.mem_write(0xea8d2c,struct.pack('>I',0x1234))
    for reg,val in ((UC_PPC_REG_1,0x2008000),(UC_PPC_REG_29,0x5000),(UC_PPC_REG_30,0x2008070),
                    (UC_PPC_REG_3,0x2008070),(UC_PPC_REG_7,0xd60000)):u.reg_write(reg,val)
    calls=[]
    def hook(uc,addr,size,_):
        if addr==cache:
            calls.append((uc.reg_read(UC_PPC_REG_3),uc.reg_read(UC_PPC_REG_4),
                          bytes(uc.mem_read(uc.reg_read(UC_PPC_REG_5),2))))
    u.hook_add(UC_HOOK_CODE,hook)
    resume=site(key,PPC_RESUME)
    u.emu_start(0x2000000,resume,count=len(words)+1)
    assert u.reg_read(UC_PPC_REG_PC)==resume
    assert calls==[(0x5000,PPC_LIST,b'\0\1')]
    assert u.reg_read(UC_PPC_REG_3)==0x2008070 and u.reg_read(UC_PPC_REG_7)==0xd60000
    assert u.reg_read(UC_PPC_REG_4)==0x1234
    if raw is None:return
    w=lambda a:struct.unpack_from('>I',raw,a-0x10000)[0]
    for a,v in PPC_ORIGINAL.items():assert w(site(key,a))==v,hex(a)
    # bl from the preloader to the request function
    bl=site(key,0x7de824)
    assert w(bl)>>26==18 and bl+((w(bl)&0x3fffffc)^0x2000000)-0x2000000==cache
    slot=lambda a:struct.unpack_from('>I',raw,a-0xe40000+0xe30000)[0]
    text=lambda p,s:raw[p-0x10000:].startswith(s)
    assert text(slot(SLOT_STARTUP),STARTUP) and text(slot(SLOT_START),START)
    assert text(slot(SLOT_LIST0),ORGANIC)


def test4(tree,v,raw=None):
    from tools.ps4 import VERS, REGIONS
    s=X86[v]
    lines=tree.findall(f"Metadata[@AppVer='{v}']/PatchList/Line")
    writes=[(int(l.get('Address'),16)-0x400000,bytes.fromhex(l.get('Value'))) for l in lines]
    assert writes==x86_writes(v)
    first,last=REGIONS['intro']
    assert len(writes[1][1])<=last-first
    if raw is not None:
        delta=VERS[v][0]
        at=lambda a,n:raw[a+0x400000-delta:a+0x400000-delta+n]
        rip=lambda a:a+7+struct.unpack('<i',at(a+3,4))[0]
        assert at(s['site'],3)==bytes.fromhex('488d35') and rip(s['site'])==s['startup']
        assert at(s['startup'],len(STARTUP))==STARTUP and at(s['start'],len(START))==START
        assert at(s['resume'],7)==bytes.fromhex('4c8db598feffff')
        assert at(s['site']-8,8)==bytes.fromhex('0048898598feffff')
        # Preloader: mov word [rbp-0x30],0x100 / lea rdx,[rbp-0x30] / call cache
        p=s['preload']
        assert at(p-10,6)==bytes.fromhex('66c745d00001') and at(p,1)==b'\xe8'
        assert p+5+struct.unpack('<i',at(p+1,4))[0]==s['cache']
        # Static list: lea rbx,[list] / mov [rbx],r15 / lea rsi,[ui/start.scene] / ...
        i=s['init']
        assert at(i,3)==bytes.fromhex('488d1d') and rip(i)==s['list']
        assert at(i+10,3)==bytes.fromhex('488d35') and at(rip(i+10),len(START_SCENE))==START_SCENE
        assert at(i+33,3)==bytes.fromhex('488d35') and at(rip(i+33),len(ORGANIC))==ORGANIC
        assert at(cave_address(v),4)==bytes.fromhex('554889e5')
    # Run the hook and cave with the request stubbed.
    u=Uc(UC_ARCH_X86,UC_MODE_64)
    u.mem_map(0,0x2000000)
    for addr,buf in writes:u.mem_write(addr,buf)
    u.mem_write(s['cache'],b'\xc3')
    u.reg_write(UC_X86_REG_RBX,0x1234)
    u.reg_write(UC_X86_REG_RBP,0x1f80000)
    u.reg_write(UC_X86_REG_RSP,0x1f80000-0x170)
    calls=[]
    def hook(uc,addr,size,_):
        if addr==s['cache']:
            calls.append((uc.reg_read(UC_X86_REG_RDI),uc.reg_read(UC_X86_REG_RSI),
                          bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX),2))))
    u.hook_add(UC_HOOK_CODE,hook)
    u.emu_start(s['site'],s['resume'],count=40)
    assert u.reg_read(UC_X86_REG_RIP)==s['resume']
    assert calls==[(0x1234,s['list']+8*i,b'\0\1') for i in range(QUEUED)]
    assert u.reg_read(UC_X86_REG_RSI)==s['start'] and u.reg_read(UC_X86_REG_RBX)==0x1234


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
    print(TITLE,args[0],'title screen load and background preload OK')
