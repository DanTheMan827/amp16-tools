"""Execute the linked C patch with mocked game and filesystem functions.
Unicorn PPC32 runs the C and branch logic. Model PPU doubleword saves,
loads and clrldi in the adapter, since this emulator lacks those opcodes.
"""
import struct,re,yaml
from unicorn import *
from unicorn.ppc_const import *
from tools.ps3 import payload,ROOT,PPU
from tools.targets import BASE,site
def run(base,short=False,missing=False,region=1):
    u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
    reg=lambda i:UC_PPC_REG_0+i
    def get(i):return u.reg_read(reg(i))
    def setr(i,v):u.reg_write(reg(i),v&0xffffffff)
    def store(a,v,n=4):u.mem_write(a,int(v).to_bytes(n,'big'))
    def load(a,n=4):return int.from_bytes(u.mem_read(a,n),'big')
    def text(a):return bytes(u.mem_read(a,1024)).split(b'\0')[0].decode()
    u.mem_map(base,65536)
    u.mem_write(base,image[:464] if short else image)
    u.mem_map(0x10000,0xf00000)
    u.mem_map(0xd0000000,0x100000)
    u.reg_write(UC_PPC_REG_MSR,0x2000)
    u.reg_write(UC_PPC_REG_LR,hook-4)
    store(0xeb49ec,0x18000);store(0x18000+68,region)
    here=0x20000
    def alloc(n):
        nonlocal here
        addr=here;here+=(n+15)&~15
        return addr
    syms={}
    def sym(s):
        if s not in syms:
            syms[s]=alloc(len(s)+1);u.mem_write(syms[s],s.encode()+b'\0')
        return syms[s]
    def arr(seq):
        obj=alloc(16);nodes=alloc(8*len(seq));store(obj,nodes);store(obj+8,1);store(obj+12,len(seq),2)
        for x in seq:
            if isinstance(x,list):v,t=arr(x),16
            elif isinstance(x,str):v,t=sym(x),5
            elif isinstance(x,float):v,t=int.from_bytes(struct.pack('>f',x),'big'),1
            elif isinstance(x,tuple):v,t=sym(x[0]),18
            else:v,t=x,0
            store(nodes,v);store(nodes+4,t);nodes+=8
        return obj
    def children(p):
        start=load(p)
        return [load(a) for a in range(start,start+8*load(p+12,2),8) if load(a+4)==16]
    def find(p,s):return next((x for x in children(p) if load(load(x))==sym(s)),0)
    db=arr(['db',['songs',['World1',['BASE']]],['unlock_tokens'],['campaign']])
    songs=find(db,'songs');world=find(songs,'World1')
    setr(1,0xd0080730);setr(2,0xe8dc58);setr(3,songs);setr(24,alloc(256));setr(31,db)
    before=[get(i) for i in range(32)]
    root='/dev_hdd0/game/NPUB31810/USRDIR/ps3/custom_songs'
    if region==5:root=root.replace('NPUB31810','NPEB02398')
    entries=iter(['.','..','skip.zip','regular','mismatch','incomplete','invalid','sample','sample'])
    raw=b'\xef\xbb\xbf(mogg_path sample.mogg)(midi_path sample.mid)(song_info (length 76:0:0))(tracks (drums (0 1)))(arena_path ConstructoP2)(title "Demo")(artist "Example")(bpm 112.5)(desc "Sample")'
    logs=[];opened=False;buf=b''
    def call(k):
        nonlocal opened,buf
        a,b,c,d,e=[get(i) for i in range(3,8)]
        if k=='tty':logs.append(text(a).strip())
        elif k=='fs_opendir':
            assert text(a)==root
            if missing:return -1
            store(b,3);opened=True
        elif k=='fs_readdir':
            assert a==3 and opened
            s=next(entries,None);store(c,258 if s else 0,8)
            if s:u.mem_write(b,bytes([2 if s in ('skip.zip','regular') else 1,len(s)])+s.encode())
        elif k=='fs_closedir':assert a==3;opened=False
        elif k=='fs_stat':
            assert text(a).startswith(root+'/')
            assert 'regular' not in text(a)
            if 'incomplete' in text(a):return -1
            store(b,0x81ff)
        elif k=='fs_open':
            assert text(a).endswith('.moggsong') and b==d==e==0
            if 'mismatch' in text(a):
                assert text(a)==root+'/mismatch/mismatch.moggsong'
                return -1
            buf=b'(' if 'invalid' in text(a) else raw
            store(c,4)
        elif k=='fs_read':
            assert a==4;n=min(len(buf),c,47);store(d,n,8)
            if n:u.mem_write(b,buf[:n]);buf=buf[n:]
        elif k=='fs_close':assert a==4
        elif k=='game_Symbol':store(a,sym(text(b)))
        elif k=='game_FindArray':return find(a,text(b))
        elif k=='game_NodeStr':return load(a)
        elif k=='game_DataReadString':
            t=text(b)
            assert t.count("'SAMPLE'")==4 and raw[3:].decode() in t and t.endswith('(type 5))\n0\n')
            store(a,arr([['SAMPLE','SAMPLE','unlock_extra','unlock_extra_desc','black','CAMPVO_song_extra'],
                ['beat_num',0,0,'SAMPLE'],['SAMPLE',['mogg_path','sample.mogg'],['midi_path','sample.mid'],
                ['song_info',1],['tracks',1],['arena_path','ConstructoP2'],['title',('Demo',)],
                ['artist',('Example',)],['bpm',112.5],['desc',('Sample',)],['type',5]],0]))
        elif k=='game_Resize':
            n=load(a+12,2);assert b==n+1
            p=alloc(8*b);u.mem_write(p,bytes(u.mem_read(load(a),8*n)));store(a,p);store(a+12,b,2)
        elif k=='game_DataArrayDtor':assert load(a+8)==0
        elif k=='game_PoolFree':assert a==16 and text(c)=='DataArray'
        else:raise AssertionError(k)
        return 0
    addresses={site(key,int(a,16)):s for s,a in re.findall(r'^bridge (\w+),(0x\w+)',(ROOT/'src/ps3/bridges.h').read_text(),re.M)}
    def step(u,pc,size,user):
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
    try:u.emu_start(base,hook+4,count=2000000)
    except Exception:
        print('PC',hex(u.reg_read(UC_PPC_REG_PC)),logs);raise
    assert u.reg_read(UC_PPC_REG_PC)==hook+4
    assert u.reg_read(UC_PPC_REG_LR)==hook-4
    for i in [1,2,*range(13,32)]:assert get(i)==before[i],i
    assert load(get(24)+116)==songs and not opened
    if short:assert not logs
    elif missing:assert 'no custom_songs' in logs[-1]
    else:
        assert len(children(world))==2 and len(children(find(db,'campaign')))==1
        song=find(world,'SAMPLE')
        assert text(load(song+4))=='custom_songs/sample/sample.moggsong'
        assert text(load(load(find(find(db,'unlock_tokens'),'SAMPLE'))+8))=='Demo'
        assert load(load(find(song,'bpm'))+8)==112
        assert load(load(find(song,'desc'))+12)==5
        assert 'already registered' in logs[-2] and 'scan done' in logs[-1]
    print(hex(base),logs or 'truncation check passed')
for key in [PPU,BASE]:
    hook=site(key,0x70ceac)
    image,entry,stubs=payload('registration',key=key)
    rows=next(iter(yaml.safe_load((ROOT/'dist/RPCS3/custom_songs.yml').read_text())[key].values()))['Patch']
    rows=rows[rows.index(['calloc',hook,len(image)//4])+1:]
    end=next((i for i,r in enumerate(rows) if r[0]=='calloc'),len(rows))
    assert b''.join(struct.pack('>I',v) for t,a,v in rows[:end] if t=='be32' and a==0)==image
    for region in [1,5]:
        for base in (0x1080000,0x1620000): run(base,region=region)
        run(0x1080000,missing=True,region=region)
    run(0x1080000,short=True)
