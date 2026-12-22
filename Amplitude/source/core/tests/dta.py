"""Execute the XML hook with mocked engine I/O. Optional image-backed test
executes the original caller and runtime resource reader around the hook."""
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
from tools.ps4 import DTA_SITE, VERS, ROOT
from tools.features import enabled
import xml.etree.ElementTree as ET
import struct, os
from pathlib import Path

def check(v, brand, filename):
    a = DTA_SITE[v]
    delta = VERS[v][0]
    newer = v == '01.01'
    resolve, op, failed, close, read, parse, assign = (
        (0x6132b0,0x9609e0,0x960d40,0x960b20,0x62a940,0x938030,0xdd11d0)
        if newer else
        (0x6129b0,0x95fd80,0x9600e0,0x95fec0,0x62a040,0x9373d0,0xdd0570))
    u = Uc(UC_ARCH_X86, UC_MODE_64)
    u.mem_map(0x10000,0x2000000)
    put, get = u.mem_write, u.mem_read
    def ptr(p,x): put(p,struct.pack('<Q',x))
    def val(p): return int.from_bytes(get(p,8),'little')
    def string(p): return bytes(get(p,512)).split(b'\0')[0]
    image = os.environ.get('AMP_TEST_101' if newer else 'AMP_TEST_100')
    if image:
        put(delta,Path(image).read_bytes())
        ptr(0x1795368 if newer else 0x1791368,0x80000)
    for line in ET.parse(ROOT/'dist'/v/brand/filename).iter('Line'):
        put(int(line.get('Address'),16),bytes.fromhex(line.get('Value')))
    R, S, C, T, A, SP = 0x12000,0x13000,0x14000,0x15000,0x16000,0x80000
    ptr(R+8,S)
    ptr(C+8,T)
    rd,wr = u.reg_read,u.reg_write
    args = (UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_RDX, UC_X86_REG_RCX, UC_X86_REG_R8)
    def engine(cpu,pc,size,user):
        d,s,x,c,h = map(rd,args)
        if pc==resolve:
            assert d==S and x==C
            ptr(h,123 if compiled else 0)
            put(c,b'\1')
            wr(UC_X86_REG_RAX,1)
        elif pc==op:
            assert x==0 and c==1
            paths.append(string(s))
            put(d+0x30,paths[-1]+b'\0')
        elif pc==failed:
            wr(UC_X86_REG_RAX,int(paths[-1] not in existing))
        elif pc==close:
            closes.append(d)
        elif pc in (parse,read):
            assert x==int(pc==parse) and string(s+0x30)==source
            assert paths[-1] in existing
            if pc==parse:
                ptr(d,A)
                put(A+16,struct.pack('<I',1))
            else:
                assert d==R
                ptr(R+40,A)
        elif pc==assign:
            assert d==R+40 and val(s)==A
            ptr(d,A)
            put(A+16,struct.pack('<I',2))
    for pc in [resolve,op,failed,close]+([parse,assign] if image else [read]):
        put(pc,b'\xc3')
        u.hook_add(UC_HOOK_CODE,engine,begin=pc,end=pc)
    for source in [b'config/amplitude.dta',b'config/include/version.dta',
                   b'ui/locale/eng/locale_keep.dta',b'custom_songs/a/a.moggsong']:
        sibling = b'ps4/'+source
        put(S,source+b'\0')
        put(T,sibling+b'_dta_ps4\0')
        for compiled,existing,expected in [(True,[source,sibling],[]),
                (False,[source,sibling],[source]),(False,[sibling],[source,sibling]),
                (False,[],[source,sibling])]:
            paths,closes=[],[]
            ptr(R+40,0)
            wr(UC_X86_REG_RSP,SP)
            wr(UC_X86_REG_R12,R)
            wr(UC_X86_REG_RBP,SP+0x960)
            wr(UC_X86_REG_R14,C)
            for reg,value in zip(args,[0,0,C,SP+0x21,SP+0x18]): wr(reg,value)
            # Execute the modified first argument and the call instruction.
            u.emu_start(a-29,a-24,count=3)
            assert rd(UC_X86_REG_RDI)==R
            u.ctl_flush_tb()
            u.emu_start(a,a+5,count=30000)
            assert rd(UC_X86_REG_RIP)==a+5 and rd(UC_X86_REG_RSP)==SP
            assert rd(UC_X86_REG_AL)==compiled and get(SP+0x21,1)==b'\0'
            assert paths==expected and len(closes)==len(paths)
            assert val(R+40)==(A if existing and not compiled else 0)
            if image:
                u.emu_start(a+5,a+13 if compiled else a+13+0x1c8,count=3)
                assert rd(UC_X86_REG_RIP)==(a+13 if compiled else a+13+0x1c8)
    print(v,brand,'DTA path and ownership tests passed')

if 'text_dta' in enabled('ps4'):
    for v in VERS:
        for brand,filename in [('shadPS4','Amplitude.xml'),('GoldHEN','CUSA02480.xml')]:
            check(v,brand,filename)
