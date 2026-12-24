"""Run the PS3 text DTA payload on Unicorn PPC32 with mocked resolver,
FileStream and runtime reader. Same cases as the PS4 DTA test: a compiled
file wins, then the logical text path, then the ps3/ sibling of the
compiled name. The adapter's PPU64 saves are modeled as in the other tests."""
import struct,re,yaml
from unicorn import *
from unicorn.ppc_const import *
from tools.ps3 import payload,ROOT,PPU,TEXT_DTA
from tools.targets import BASE,site

def run(base,source,compiled,existing,short=False):
    u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
    reg=lambda i:UC_PPC_REG_0+i
    def get(i):return u.reg_read(reg(i))
    def setr(i,v):u.reg_write(reg(i),v&0xffffffff)
    def store(a,v,n=4):u.mem_write(a,int(v).to_bytes(n,'big'))
    def load(a,n=4):return int.from_bytes(u.mem_read(a,n),'big')
    def string(a):return bytes(u.mem_read(a,512)).split(b'\0')[0]
    u.mem_map(base,65536)
    u.mem_write(base,image[:56] if short else image)
    u.mem_map(0x10000,0xf00000)
    u.mem_map(0xd0000000,0x100000)
    u.reg_write(UC_PPC_REG_MSR,0x2000)
    R,S,C,T,X,A,FLAG,STAMP=0x20000,0x21000,0x22000,0x23000,0x24000,0x25000,0x26000,0x26008
    sibling=b'ps3/'+source
    store(R+4,S);u.mem_write(S,source+b'\0')
    store(C+4,T);u.mem_write(T,sibling+b'_dta_ps3\0')
    u.mem_write(X,b'.dta\0')
    store(FLAG,0x01000000);store(STAMP,0xffffffff,8)
    setr(1,0xd0080730);setr(2,0xe8dc58)
    for r,v in [(3,S),(4,X),(5,C),(6,FLAG),(7,STAMP),(30,R)]:setr(r,v)
    before=[get(i) for i in range(32)]
    paths=[];closes=[];reads=[];resolved=[]
    def call(k):
        a,b,c,d,e=[get(i) for i in range(3,8)]
        if k=='game_ResolveDta':
            assert a==S and b==X and c==C and d==FLAG and e==STAMP
            resolved.append(1)
            store(e,123 if compiled else 0,8);u.mem_write(d,b'\1')
            return 1
        if k=='game_StreamOpen':
            assert c==0 and d==1
            paths.append(string(b));u.mem_write(a+0x1c,paths[-1]+b'\0')
        elif k=='game_StreamFailed':return int(paths[-1] not in existing)
        elif k=='game_StreamClose':closes.append(a)
        elif k=='game_ReadResource':
            assert a==R and c==0 and string(b+0x1c)==source and paths[-1] in existing
            store(R+0x1c,A);reads.append(paths[-1])
            return 1
        else:raise AssertionError(k)
        return 0
    addresses={site(key,int(a,16)):s for s,a in re.findall(r'^bridge (\w+),(0x\w+)',(ROOT/'src/ps3/text_dta.S').read_text(),re.M)}
    def step(u,pc,size,user):
        if short and pc==site(key,0x12b614):   # truncated payload calls the resolver directly
            setr(3,7);u.reg_write(UC_PPC_REG_PC,u.reg_read(UC_PPC_REG_LR));return
        if pc in addresses:
            result=call(addresses[pc])
            for r in range(3,13):setr(r,0xdeadbeef)
            setr(3,result);setr(2,0xdeadbeef)
            u.reg_write(UC_PPC_REG_PC,u.reg_read(UC_PPC_REG_LR));return
        assert base<=pc<base+len(image),hex(pc)
        if pc>=base+entry-4:return
        w=load(pc);op=w>>26;r=(w>>21)&31;b=(w>>16)&31
        if op in (58,62):
            addr=get(b)+((w&65532)^32768)-32768
            if op==62:store(addr,get(r),8)
            else:setr(r,load(addr,8))
            if w&1:setr(b,addr)
        elif op==30:assert r==b and w&65535==0x20
        else:return
        u.reg_write(UC_PPC_REG_PC,pc+4)
    u.hook_add(UC_HOOK_CODE,step)
    u.emu_start(base,hook+4,count=200000)
    assert u.reg_read(UC_PPC_REG_PC)==hook+4
    for i in [1,2,*range(13,32)]:assert get(i)==before[i],i
    if short:
        assert get(3)==7 and not resolved
        return
    assert get(3)==int(compiled) and load(FLAG)>>24==0
    return paths,closes,reads,load(R+0x1c)

for key in [PPU,BASE]:
    hook=site(key,TEXT_DTA)
    image,entry,stubs=payload('text_dta',key=key)
    rows=next(iter(yaml.safe_load((ROOT/'dist/RPCS3/custom_songs.yml').read_text())[key].values()))['Patch']
    rows=rows[rows.index(['calloc',hook,len(image)//4])+1:]
    end=next((i for i,r in enumerate(rows) if r[0]=='calloc'),len(rows))
    assert b''.join(struct.pack('>I',v) for t,a,v in rows[:end] if t=='be32' and a==0)==image
    for source in [b'config/amplitude.dta',b'config/include/version.dta',
                   b'ui/locale/eng/locale_keep.dta',b'custom_songs/a/a.moggsong']:
        sibling=b'ps3/'+source
        for compiled,existing,expected in [(True,[source,sibling],[]),
                (False,[source,sibling],[source]),(False,[sibling],[source,sibling]),
                (False,[],[source,sibling])]:
            for base in (0x1080000,0x1620000):
                paths,closes,reads,array=run(base,source,compiled,existing)
                assert paths==expected and len(closes)==len(paths),(paths,expected)
                assert reads==[p for p in paths if p in existing][:1]
                assert array==(0x25000 if existing and not compiled else 0)
    run(0x1080000,b'config/amplitude.dta',False,[],short=True)
    print(hex(hook),'PS3 text DTA payload OK')
