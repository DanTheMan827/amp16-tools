"""Build a separate, position-independent C image for each XML toggle."""
from pathlib import Path
from .version import PATCH_VERSION
from .sources import c_sources
from .features import enabled,note
from .static import simple4
import xml.etree.ElementTree as ET
import struct,subprocess,hashlib,os
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'src'
VERS={
 '01.00':(0x3f6030,0x4d640e,0x925ff0,0x5b0a1b,0xa5db00,
 '656f56e766e24bca99117a70b0c11548e9054a6a942caa23d6623856cea6d0d1'),
 '01.01':(0x3f6010,0x4d657e,0x926c50,0x5b131b,0xa5e760,
 '02725f42ac93e7857be5febc9719289f0104908f03aa66c7801615ce8ea35cdc')}
# Each start is an existing wrapper boundary inside the supplied FMOD cave.
# The intro region belongs to the separate Skip Intro patch.
REGIONS={'registration':(0,0x1f80),'intro':(0x1f80,0x20a0),'preview':(0x20a0,0x21b0),'text_dta':(0x21b0,0x25a0),'speed':(0x25a0,0x28d0),'wrap':(0x28d0,0x2b00)}
DTA_SITE={'01.00':0x629d2a,'01.01':0x62a62a}
# Song select calls the world list builder here. Load Loose Files rescans first.
REFRESH_SITE={'01.00':0x4d64a9,'01.01':0x4d6619}
WORLD_LIST=0x40db70
LABELS={'speed':('Song Select - Faster animation','Sets animation time to 50 ms.'),
        'wrap':('Song Select - Wrap at both ends','Enables the native wrap flag.')}
def call(addr,target):
    return b'\xe8'+struct.pack('<i',target-addr-5)

def compile_one(v,k,refresh=False):
    delta,site,ctor,preview,cave,sha=VERS[v]
    start,end=[cave+i for i in REGIONS[k]]
    name='10'+v[-1]
    out=ROOT/'build'/name/k
    out.mkdir(parents=True,exist_ok=True)
    def run(*args):
        return subprocess.check_output(args,cwd=out,text=True)
    cc=os.environ.get('CC','gcc')
    options=['-c','-Os','-DAMP_PS4','-fPIC','-fvisibility=hidden','-ffreestanding','-fno-stack-protector',
             '-fno-stack-clash-protection','-fcf-protection=none','-fno-asynchronous-unwind-tables',
             '-fno-unwind-tables','-fno-builtin','-fno-jump-tables','-mno-red-zone','-mno-avx',
             '-mgeneral-regs-only','-Wall','-Werror']
    objs=[]
    if k=='registration':
        options.remove('-mgeneral-regs-only')
        first='amp_entry'
    elif k=='preview':
        first='last_event_tick'
    elif k=='text_dta':
        first='amp_dta'
    else:
        first='init'
        options.append('-DSET_'+k.upper())
    adapter='registration.S' if k=='registration' else 'ui.S'
    if 'AMP_OBJECTS' in os.environ:
        directory = Path(os.environ['AMP_OBJECTS'])/'ps4'/k
        if k not in ('preview','text_dta'):
            objs.append(directory/'entry.o')
        objs.extend(directory/(Path(c).stem+'.o') for c in c_sources('ps4',k))
    else:
        if k not in ('preview','text_dta'):
            run(cc,*options,SRC/'ps4'/adapter,'-o','entry.o')
            objs.append('entry.o')
        for source in c_sources('ps4',k):
            obj=Path(source).stem+'.o'
            run(cc,*options,'-Wmissing-prototypes',SRC/source,'-o',obj)
            objs.append(obj)
    for obj in objs:
        for row in run('readelf','-Wr',obj).splitlines():
            if 'R_X86_64_' in row and row.split()[2] not in ('R_X86_64_PC32','R_X86_64_PLT32'):
                raise ValueError(row)
    ld=(SRC/'ps4'/('syms'+name+'.ld')).read_text()+f'''
constructor = {ctor};
ENTRY({first})
SECTIONS {{
  . = {start};
  .cave : {{ *(.text.entry) *(.text .text.*) *(.rodata .rodata.*) }}
  ASSERT(. <= {end}, "patch exceeds reserved space")
  .invalid : {{ *(.bss* .data* .got* .plt*) }}
  ASSERT(SIZEOF(.invalid) == 0, "unexpected writable section")
  /DISCARD/ : {{ *(.eh_frame* .note* .comment) }}
}}
'''
    (out/'patch.ld').write_text(ld)
    run('ld','-nostdlib','-static','-T','patch.ld','--no-dynamic-linker','-o','patch.elf',*objs)
    run('objcopy','-O','binary','-j','.cave','patch.elf','patch.bin')
    code=(out/'patch.bin').read_bytes()
    syms={s.split()[2]:int(s.split()[0],16) for s in run('nm','patch.elf').splitlines() if len(s.split())==3}
    assert syms[first]==start and 0<len(code)<=end-start
    lines=[(start+i,code[i:i+48]) for i in range(0,len(code),48)]
    if k=='registration':
        lines.append((0x40f4f7,call(0x40f4f7,start)+b'\x90'*3))
        assert ('amp_refresh_entry' in syms)==refresh
        if refresh:
            a=REFRESH_SITE[v]
            lines.append((a,call(a,syms['amp_refresh_entry'])))
    elif k=='preview':
        # Replace the identity call and both unchecked loads. The existing
        # signed max comparison still consumes eax and updates r13d.
        lines.append((preview,call(preview,start)+b'\x90'*7))
    elif k=='text_dta':
        # Supply the DataResource in rdi instead of only its path. Preserve
        # the shared timestamp fixes for other users of the resource resolver.
        a=DTA_SITE[v]
        lines.extend([(a-29,bytes.fromhex('4c89e79090')),(a,call(a,start))])
        lines.extend(simple4[v,'text_dta'][2])
    else:
        init=site+{'speed':0,'wrap':16}[k]
        lines.append((init,call(init,start)))
    print(v,k,len(code),'bytes')
    return lines

def verify(v,groups,raw):
    delta,site,ctor,preview,cave,sha=VERS[v]
    if raw is not None:
        assert hashlib.sha256(raw).hexdigest()==sha,'Unexpected PS4 executable'
        checks={site:bytes.fromhex('bfd8000000'),site+16:call(site+16,ctor),
                0x40f4f7:bytes.fromhex('49898424a0000000'),
                preview:bytes.fromhex('e8004c0000488b40088b40f84139c5440f4ce8'),
                preview+5+0x4c00:bytes.fromhex('4889f8c3')}
        checks[REFRESH_SITE[v]]=call(REFRESH_SITE[v],WORLD_LIST)
        a=DTA_SITE[v]
        checks[a-29]=bytes.fromhex('498b7c2408')
        checks[a]=call(a,0x6129b0 if v=='01.00' else 0x6132b0)+bytes.fromhex('84c00f84c8010000')
        for first,last in REGIONS.values():checks[cave+first]=bytes.fromhex('554889e5')
        for a,b in checks.items():assert raw[a-delta:a-delta+len(b)]==b,hex(a)
    used=set()
    for name,note,writes in groups.values():
        for addr,buf in writes:
            touched=set(range(addr,addr+len(buf)))
            assert not used.intersection(touched),hex(addr)
            if raw is not None:assert 0<=addr-delta<=len(raw)-len(buf)
            used.update(touched)

def xml(allgroups,kind,folder):
    root=ET.Element('Patch')
    ET.SubElement(ET.SubElement(root,'TitleID'),'ID').text='CUSA02480'
    for v,groups in allgroups.items():
        for k,(name,note,writes) in groups.items():
            attr=dict(Title='Amplitude',Name=name,Note=note,Author='DanTheMan827',
                      PatchVer=PATCH_VERSION,AppVer=v,AppElf='eboot.bin')
            if kind=='shadPS4':attr['isEnabled']='false'
            patch=ET.SubElement(ET.SubElement(root,'Metadata',**attr),'PatchList')
            for a,b in writes:ET.SubElement(patch,'Line',Type='bytes',Address=f'0x{a:08x}',Value=b.hex())
    ET.indent(root)
    path=ROOT/'dist'/folder/kind/('Amplitude.xml' if kind=='shadPS4' else 'CUSA02480.xml')
    path.parent.mkdir(parents=True,exist_ok=True)
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
    ET.parse(path)

def make_groups(v,keys,images):
    groups={}
    if keys:
        writes=[]
        for key in keys:
            if key=='refresh':continue  # part of the registration image
            writes.extend(images[key] if key in REGIONS else simple4[v,key][2])
        groups['custom_songs']=('Load Loose Files',note(keys),writes)
    for key in LABELS:
        groups[key]=(*LABELS[key],images[key])
    return groups

def all_patches(versions,images):
    keys=enabled('ps4')
    allgroups={}
    for v in versions:
        code={k:compile_one(v,k,'refresh' in keys) for k in REGIONS if k in keys or k in LABELS}
        groups=make_groups(v,keys,code)
        verify(v,groups,images.get(v))
        allgroups[v]=groups
        for kind in ['shadPS4','GoldHEN']:xml({v:groups},kind,v)
    if len(versions)==2:
        for kind in ['shadPS4','GoldHEN']:xml(allgroups,kind,'BothVersions')
