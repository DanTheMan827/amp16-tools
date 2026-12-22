"""Exercise emitted UI and preview hooks, modeling PPU64 register saves."""
from tools.features import enabled
from unicorn import *
from unicorn.ppc_const import *
from unicorn.x86_const import *
import yaml,struct,re,xml.etree.ElementTree as ET
from tools.ps3 import ROOT,PPU
from tools.ps4 import VERS
L,S,O,SP=0x21000,0x25000,0x27000,0xd00000
from tools.targets import BASE,site as ps3site
def test(v,key=PPU):
    p=v=='PS3'
    keys=enabled('ps3' if p else 'ps4')
    u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN) if p else Uc(UC_ARCH_X86,UC_MODE_64)
    u.mem_map(0x10000,0x1200000)
    rd,wr=u.reg_read,u.reg_write
    if p:
        start={}
        base=0x1080000
        pos=end=0
        for name in ['speed','wrap']+(['custom_songs'] if keys else []):
            data=yaml.safe_load((ROOT/'dist/RPCS3'/(name+'.yml')).read_text())
            for t,a,x in next(iter(data[key].values()))['Patch']:
                if t=='calloc':
                    assert pos==end
                    base+=65536
                    start[a]=pos=base
                    end=base+4*x
                elif not a:
                    assert pos<end
                    u.mem_write(pos,x.to_bytes(4,'big'))
                    pos+=4
            assert pos==end
        assert not set(start).intersection((0x7eaea4,0x4b1ff0,0x812448))
        def get(i):return rd(UC_PPC_REG_0+i)
        def setr(i,x):wr(UC_PPC_REG_0+i,x&0xffffffff)
        def load(a,n=4):return int.from_bytes(u.mem_read(a,n),'big')
        def step(u,pc,size,user):
            w=load(pc);op=w>>26;r=(w>>21)&31;b=(w>>16)&31
            if op in (58,62):
                addr=get(b)+((w&65532)^32768)-32768
                if op==62:u.mem_write(addr,get(r).to_bytes(8,'big'))
                else:setr(r,load(addr,8))
                if w&1:setr(b,addr)
            elif op==30:assert r==b and w&65535==0x20
            else:return
            wr(UC_PPC_REG_PC,pc+4)
        u.hook_add(UC_HOOK_CODE,step)
        wr(UC_PPC_REG_MSR,0x2000)
        setr(1,SP);setr(29,S);setr(31,L)
        for a in [0x7eae9c,0x7eaea0]:
            a=ps3site(key,a)
            u.emu_start(start[a],a+4,count=5000)
            assert rd(UC_PPC_REG_PC)==a+4 and get(1)==SP
        assert load(S+28)==L and get(3)==108
        preview=ps3site(key,0xc1610)
        assert (preview in start)==('preview' in keys)
    else:
        _,site,ctor,preview,_,_=VERS[v]
        touched=set()
        for line in ET.parse(ROOT/'dist'/v/brand/file).iter('Line'):
            a=int(line.get('Address'),16)
            data=bytes.fromhex(line.get('Value'))
            touched.update(range(a,a+len(data)))
            u.mem_write(a,data)
        assert (preview in touched)==('preview' in keys)
        removed=(0x920328,0x503ab5) if v=='01.00' else (0x920f88,0x5043b5)
        assert not touched.intersection((site+5,*removed))
        u.mem_write(ctor,b'\xc3')
        wr(UC_X86_REG_RSP,SP);wr(UC_X86_REG_RBX,L);wr(UC_X86_REG_R14,S)
        u.mem_write(S+48,L.to_bytes(8,'little'))
        for a in (site,site+16):
            u.emu_start(a,a+5,count=5000)
            assert rd(UC_X86_REG_RIP)==a+5 and rd(UC_X86_REG_RSP)==SP
        assert rd(UC_X86_REG_EDI)==216
    assert u.mem_read(L+(228 if p else 368),4)==struct.pack('>f' if p else '<f',.05)
    assert u.mem_read(L+(272 if p else 412),1)==b'\1'
    if 'preview' in keys:
        base=0x34000
        u.mem_write(base,struct.pack('>4I' if p else '<4I',123,1,456,2))
        for lo,hi,want in [(0,0,0),(0,base,0),(8,8,0),(16,8,0),(8,20,0),
                           (base,base+8,123),(base,base+16,456)]:
            if p:
                u.mem_write(O+4,struct.pack('>II',lo,hi))
                setr(3,O)
                u.emu_start(start[preview],preview+28,count=500)
                assert rd(UC_PPC_REG_PC)==preview+28 and get(1)==SP
                assert get(4)==want
            else:
                u.mem_write(O,struct.pack('<QQ',lo,hi))
                wr(UC_X86_REG_RDI,O)
                u.emu_start(preview,preview+12,count=500)
                assert rd(UC_X86_REG_RIP)==preview+12 and rd(UC_X86_REG_RSP)==SP
                assert rd(UC_X86_REG_EAX)==want
    print(v,brand,'hooks OK')
brand='RPCS3'
test('PS3')
test('PS3',BASE)
for brand,file in [('shadPS4','Amplitude.xml'),('GoldHEN','CUSA02480.xml')]:
    for version in VERS:test(version)
