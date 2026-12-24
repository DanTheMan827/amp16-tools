"""Run the PS3 song select refresh payload on Unicorn PPC32 with mocked game
calls: an unchanged song, a changed title, a new folder, a removed folder
and a failed listing. The adapter's PPU64 saves are modeled as in
registration_ps3.py. Array references are tracked to catch double releases."""
import struct,re,yaml
from unicorn import *
from unicorn.ppc_const import *
from tools.ps3 import payload,ROOT,PPU,REFRESH
from tools.targets import BASE,site

def run(base,listing,titles,fail=False,short=False):
    u=Uc(UC_ARCH_PPC,UC_MODE_PPC32|UC_MODE_BIG_ENDIAN)
    reg=lambda i:UC_PPC_REG_0+i
    def get(i):return u.reg_read(reg(i))
    def setr(i,v):u.reg_write(reg(i),v&0xffffffff)
    def store(a,v,n=4):u.mem_write(a,int(v).to_bytes(n,'big'))
    def load(a,n=4):return int.from_bytes(u.mem_read(a,n),'big')
    def text(a):return bytes(u.mem_read(a,1024)).split(b'\0')[0].decode()
    u.mem_map(base,65536)
    u.mem_write(base,image[:200] if short else image)
    u.mem_map(0x10000,0xf00000)
    u.mem_map(0xd0000000,0x100000)
    u.reg_write(UC_PPC_REG_MSR,0x2000)
    u.reg_write(UC_PPC_REG_LR,hook-4)
    store(0xeb49ec,0x18000);store(0x18000+68,1)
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
    def arr(seq,file=None):
        obj=alloc(16);nodes=alloc(8*len(seq));store(obj,nodes);store(obj+8,1);store(obj+12,len(seq),2)
        if file:store(obj+4,sym(file))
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
    desc=lambda t:t   # registration stores desc as a symbol
    def song(name,title):
        """The arrays registration builds for one folder."""
        ID=name.upper()
        return [['%s'%ID,'%s'%title,'unlock_extra','unlock_extra_desc','black','CAMPVO_song_extra'],
                ['beat_num',0,0,ID],
                [ID,['mogg_path',f'{name}.mogg'],['midi_path',f'{name}.mid'],['song_info',1],['tracks',1],
                 ['arena_path','ConstructoP2'],['title',(title,)],['artist',('Example',)],['bpm',112],
                 ['desc',desc(f'{name} desc')],['type',5]]]
    # Previously registered: ALPHA (title Alpha) and BETA.
    old={n:song(n,t) for n,t in [('alpha','Alpha'),('beta','Beta')]}
    def custom(entry,name):
        return arr(entry,f'custom_songs/{name}/{name}.moggsong')
    world=arr(['World1',['RETAIL']])
    unlock=arr(['unlock_tokens',['RETAIL','song_retail']])
    campaign=arr(['campaign',['beat_num',0,0,'RETAIL']])
    def append(a,obj):
        n=load(a+12,2);p=alloc(8*(n+1));u.mem_write(p,bytes(u.mem_read(load(a),8*n)))
        store(p+8*n,obj);store(p+8*n+4,16);store(a,p);store(a+12,n+1,2)
    for name,(un,ca,wo) in old.items():
        append(unlock,arr(un));append(campaign,arr(ca));append(world,custom(wo,name))
    songs=arr(['songs',0]);store(load(songs)+8,world);store(load(songs)+12,16)
    db=arr(['db',0,0,0])
    for i,a in enumerate((songs,unlock,campaign),1):store(load(db)+8*i,a);store(load(db)+8*i+4,16)
    config=arr(['config',0]);store(load(config)+8,db);store(load(config)+12,16)
    released=[];roots=[]
    setr(1,0xd0080730);setr(2,0xe8dc58);setr(4,0x1234);setr(5,0)
    before=[get(i) for i in range(32)]
    root='/dev_hdd0/game/NPUB31810/USRDIR/ps3/custom_songs'
    entries=iter(listing);logs=[];opened=False;buf=b''
    def call(k):
        nonlocal opened,buf
        a,b,c,d,e=[get(i) for i in range(3,8)]
        if k=='tty':logs.append(text(a).strip())
        elif k=='game_SystemConfig':return config
        elif k=='fs_opendir':
            assert text(a)==root
            store(b,3);opened=True
        elif k=='fs_readdir':
            assert a==3 and opened
            if fail:return -1
            s=next(entries,None);store(c,258 if s else 0,8)
            if s:u.mem_write(b,bytes([1,len(s)])+s.encode())
        elif k=='fs_closedir':assert a==3;opened=False
        elif k=='fs_stat':store(b,0x81ff)
        elif k=='fs_open':
            assert text(a).endswith('.moggsong')
            buf=f'(title "{titles[text(a).split("/")[-2]]}")'.encode();store(c,4)
        elif k=='fs_read':
            n=min(len(buf),c);store(d,n,8)
            if n:u.mem_write(b,buf[:n]);buf=buf[n:]
        elif k=='fs_close':pass
        elif k=='game_Symbol':store(a,sym(text(b)))
        elif k=='game_FindArray':return find(a,text(b))
        elif k=='game_NodeStr':return load(a)
        elif k=='game_DataReadString':
            t=text(b);name=re.search(r"\('(\w+)'",t).group(1).lower()
            un,ca,wo=song(name,titles[name])
            wo[9][1]=(wo[9][1],)          # the parser returns desc as a string
            store(a,arr([un,ca,wo,0]));roots.append(load(a))
        elif k=='game_Resize':
            n=load(a+12,2);p=alloc(8*b)
            if b>n:u.mem_write(p,bytes(u.mem_read(load(a),8*n)))
            else:
                # Copies keep their reference. Dropped nodes are released.
                u.mem_write(p,bytes(u.mem_read(load(a),8*b)))
                for x in range(b,n):
                    if load(load(a)+8*x+4)==16:released.append(load(load(a)+8*x))
            store(a,p);store(a+12,b,2)
        elif k=='game_DataArrayDtor':assert load(a+8)==0;released.append(a)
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
    u.emu_start(base,hook+4,count=3000000)
    assert u.reg_read(UC_PPC_REG_PC)==hook+4
    for i in [1,2,4,5,*range(13,32)]:assert get(i)==before[i],i
    ids=lambda a:[text(load(load(x))) for x in children(a)]
    titles_now={text(load(load(x))):text(load(load(x)+8)) for x in children(unlock)}
    camp=[text(load(load(x)+24)) for x in children(campaign)]
    return logs,ids(world),titles_now,camp,[r for r in released if r not in roots]

for key in [PPU,BASE]:
    hook=site(key,REFRESH)
    image,entry,stubs=payload('refresh',key=key)
    rows=next(iter(yaml.safe_load((ROOT/'dist/RPCS3/custom_songs.yml').read_text())[key].values()))['Patch']
    rows=rows[rows.index(['calloc',hook,len(image)//4])+1:]
    end=next((i for i,r in enumerate(rows) if r[0]=='calloc'),len(rows))
    assert b''.join(struct.pack('>I',v) for t,a,v in rows[:end] if t=='be32' and a==0)==image
    for base in (0x1080000,0x1620000):
        # Same folders and metadata: nothing changes, nothing is released.
        logs,world,titles,camp,released=run(base,['alpha','beta'],{'alpha':'Alpha','beta':'Beta'})
        assert world==['RETAIL','ALPHA','BETA'] and camp==['RETAIL','ALPHA','BETA'],world
        assert not released and 'song list unchanged' in logs[-1],(logs,released)
        # alpha retitled, beta removed, gamma added.
        logs,world,titles,camp,released=run(base,['alpha','gamma'],{'alpha':'Alpha 2','gamma':'Gamma'})
        assert world==['RETAIL','ALPHA','GAMMA'] and camp==['RETAIL','ALPHA','GAMMA'],(world,camp)
        assert titles=={'RETAIL':'song_retail','ALPHA':'Alpha 2','GAMMA':'Gamma'},titles
        assert 'alpha: metadata changed, updated' in ' '.join(logs) and 'BETA: folder removed' in ' '.join(logs)
        assert 'song list updated' in logs[-1]
        assert len(released)==len(set(released))==5,released    # old ALPHA world and unlock, BETA unlock, campaign and world
        # A failed listing keeps every song.
        logs,world,titles,camp,released=run(base,['alpha'],{'alpha':'Alpha'},fail=True)
        assert world==['RETAIL','ALPHA','BETA'] and 'scan incomplete' in logs[-1],logs
        # Truncated payload: no C, original path.
        logs,*_=run(base,[],{},short=True)
        assert not logs
    print(hex(hook),'PS3 refresh payload OK')
