"""Execute the PS4 song select call site with the XML applied: the call goes
to the refresh entry, which must reach the shared C and then tail call the
world list builder with the original arguments and return address."""
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
from tools.ps4 import REFRESH_SITE, WORLD_LIST, ROOT
from tools.features import enabled
import xml.etree.ElementTree as ET
import struct, re

def syms(v):
    text=(ROOT/'src/ps4'/('syms10'+v[-1]+'.ld')).read_text()
    return {k:int(a,16) for k,a in re.findall(r'^(\w+)\s*=\s*(0x[0-9a-f]+);',text,re.M)}

def check(v,brand,filename):
    s=syms(v)
    u=Uc(UC_ARCH_X86,UC_MODE_64)
    u.mem_map(0x10000,0x2000000)
    for line in ET.parse(ROOT/'dist'/v/brand/filename).iter('Line'):
        u.mem_write(int(line.get('Address'),16),bytes.fromhex(line.get('Value')))
    calls=[]
    def engine(cpu,pc,size,user):
        name=next(k for k,a in s.items() if a==pc)
        calls.append(name)
        if name=='game_Symbol':
            u.mem_write(u.reg_read(UC_X86_REG_RDI),struct.pack('<Q',0x700000))
        u.reg_write(UC_X86_REG_RAX,0)
    for name in ('game_SystemConfig','game_Symbol','game_FindArray','printf'):
        u.mem_write(s[name],b'\xc3')
        u.hook_add(UC_HOOK_CODE,engine,begin=s[name],end=s[name])
    a=REFRESH_SITE[v]
    SP=0x80000
    args={UC_X86_REG_RDI:0x111111,UC_X86_REG_RSI:0x222222,UC_X86_REG_RDX:0}
    for r,x in args.items(): u.reg_write(r,x)
    for r,x in [(UC_X86_REG_RBX,0x333333),(UC_X86_REG_R12,0x444444),(UC_X86_REG_R15,0x555555)]:
        u.reg_write(r,x)
    u.reg_write(UC_X86_REG_RSP,SP)
    u.emu_start(a,WORLD_LIST,count=20000)
    assert u.reg_read(UC_X86_REG_RIP)==WORLD_LIST
    assert u.reg_read(UC_X86_REG_RSP)==SP-8
    assert struct.unpack('<Q',u.mem_read(SP-8,8))[0]==a+5
    for r,x in args.items(): assert u.reg_read(r)==x
    for r,x in [(UC_X86_REG_RBX,0x333333),(UC_X86_REG_R12,0x444444),(UC_X86_REG_R15,0x555555)]:
        assert u.reg_read(r)==x
    assert calls[0]=='game_SystemConfig' and 'printf' in calls,calls
    print(v,brand,'song select refresh hook OK')

if 'refresh' in enabled('ps4'):
    for v in REFRESH_SITE:
        for brand,filename in [('shadPS4','Amplitude.xml'),('GoldHEN','CUSA02480.xml')]:
            check(v,brand,filename)
