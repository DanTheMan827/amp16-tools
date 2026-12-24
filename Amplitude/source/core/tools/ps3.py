"""Build the RPCS3 patch from freestanding C and a PPU call adapter."""
from pathlib import Path
from contextlib import ExitStack
from .version import PATCH_VERSION
from .sources import c_sources
from .features import enabled, note
from .static import loose3, text3, resources3
import hashlib, os, subprocess, sys, struct
from elftools.elf.elffile import ELFFile


ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'build'/'ps3'
from .targets import PPU, BASE, read_ps3, write_ps3, identity, site, translate
def compile_objects(name, mode, addr):
    if 'AMP_OBJECTS' in os.environ:
        group = mode.removeprefix('SET_').lower() if mode else name
        directory = Path(os.environ['AMP_OBJECTS'])/'ps3'/group
        return [directory/'entry.o', *(directory/(Path(c).stem+'.o') for c in c_sources('ps3',name))]
    target_dir = OUT / (f'{mode.lower()}-{addr:x}' if mode else name)
    flags = ['-D'+mode, '-DCONTINUE='+hex(addr+4)] if mode else []
    if name == 'registration':
        flags.append('-DAMP_BOOT_ONLY')
    target_dir.mkdir(parents=True, exist_ok=True)
    env=dict(os.environ,TMPDIR=str(OUT),ZIG_GLOBAL_CACHE_DIR=str(OUT/'zig-cache'))
    adapter='ui.S' if name=='scroll' else name+'.S'
    units=[('powerpc64','ps3/'+adapter,'entry.o')]
    for source in c_sources('ps3',name):
        units.append(('powerpc',source,Path(source).stem+'.o'))
    for target,src,dst in units:
        cmd=[sys.executable,'-m','ziglang','cc','-target',target+'-freestanding-none','-g0','-DAMP_PS3',*flags]
        if src.endswith('.c'):
            cmd+=['-Oz','-ffreestanding','-fPIC','-fno-stack-protector','-fno-builtin','-fno-jump-tables','-Wall','-Werror','-Wmissing-prototypes']
        subprocess.run(cmd+['-c',str(ROOT/'src'/src),'-o',str(target_dir/dst)],env=env,check=True)
    return [target_dir/dst for _,_,dst in units]

def link(stub, *objects):
    """Place the PPU adapter first, then PPC32 code and read-only constants.

    RPCS3 chooses the address. All branches and constant references must
    therefore be relative. Each translation unit has its own .got2 offsets.
    """
    assert stub.elfclass == 64 and not stub.little_endian
    assert objects and all(c.elfclass == 32 and not c.little_endian for c in objects)
    data = bytearray()
    code = {}
    pools = {}
    symbols = {}

    def place(section):
        alignment = section['sh_addralign'] or 1
        assert alignment <= 16
        data.extend(bytes(-len(data) % alignment))
        start = len(data)
        data.extend(section.data())
        return start

    for obj in (stub, *objects):
        for sec in obj.iter_sections():
            if not (sec['sh_flags'] & 2 and sec.data_size):
                continue
            if sec.name not in ('.text', '.got2') and not sec.name.startswith('.rodata'):
                raise ValueError('unhandled loadable section: ' + sec.name)
        base = place(obj.get_section_by_name('.text'))
        code[obj] = (base, len(data))
        for sym in obj.get_section_by_name('.symtab').iter_symbols():
            if sym['st_info']['bind'] != 'STB_GLOBAL' or sym['st_shndx'] == 'SHN_UNDEF':
                continue
            if sym.name in symbols:
                raise ValueError('duplicate symbol: ' + sym.name)
            assert obj.get_section(sym['st_shndx']).name == '.text'
            symbols[sym.name] = base + sym['st_value']

    constants = {}
    ro = len(data)
    for obj in objects:
        for index, sec in enumerate(obj.iter_sections()):
            if sec.name.startswith('.rodata'):
                start = pools[obj, index] = place(sec)
                if sec.name == '.rodata.cst4':
                    # Zig may shuffle individual four-byte literals across builds.
                    # Keep the release ordering and remap each GOT reference.
                    raw = sec.data()
                    assert len(raw) % 4 == 0
                    order = sorted(range(0,len(raw),4), key=lambda i:raw[i:i+4], reverse=True)
                    for n,i in enumerate(order):
                        constants[obj,index,i] = 4*n
                        data[start+4*n:start+4*n+4] = raw[i:i+4]
    data.extend(bytes(-len(data) % 4))
    assert symbols['hook'] == 0 and len(data) < 0x8000

    def read(pos):
        return struct.unpack_from('>I', data, pos)[0]

    def write(pos, value):
        struct.pack_into('>I', data, pos, value & 0xffffffff)

    def branch(pos, name):
        if name not in symbols:
            raise ValueError('unresolved symbol: ' + name)
        distance = symbols[name] - pos
        assert read(pos) == 0x48000001 and distance % 4 == 0
        write(pos, 0x48000001 | (distance & 0x3fffffc))

    def relocations(obj, name):
        section = obj.get_section_by_name('.rela.' + name)
        return section.iter_relocations() if section is not None else ()

    entries = []
    for rel in relocations(stub, 'text'):
        sym = stub.get_section_by_name('.symtab').get_symbol(rel['r_info_sym'])
        assert rel['r_info_type'] == 10 and not rel['r_addend']
        branch(rel['r_offset'], sym.name)
        entries.append(symbols[sym.name])
    assert len(entries) == 1

    for obj in objects:
        base, end = code[obj]
        syms = obj.get_section_by_name('.symtab')
        # r30 points 32768 bytes beyond the shared constant pool. Convert
        # local table loads to addi without writing runtime pointers.
        offsets = {}
        for rel in relocations(obj, 'got2'):
            assert rel['r_info_type'] == 1
            sym = syms.get_symbol(rel['r_info_sym'])
            index = sym['st_shndx']
            relative = sym['st_value'] + rel['r_addend']
            if (obj,index,0) in constants:
                relative = constants[obj,index,relative & ~3] + (relative & 3)
            offset = pools[obj,index] + relative - ro
            assert 0 <= offset < len(data) - ro
            offsets[0x8000 + rel['r_offset']] = 0x8000 + offset

        literals = set()
        for rel in relocations(obj, 'text'):
            pos = base + rel['r_offset']
            typ, add = rel['r_info_type'], rel['r_addend']
            sym = syms.get_symbol(rel['r_info_sym'])
            if typ == 26 and obj.get_section(sym['st_shndx']).name == '.got2':
                write(pos, ro + add - pos)
                literals.add(pos)
            elif typ == 18 and not add:
                branch(pos, sym.name)
            else:
                raise ValueError('unsupported C relocation ' + str(rel))

        used = set()
        for pos in range(base, end, 4):
            if pos in literals:
                continue
            word = read(pos)
            key = word & 0xffff
            if word & 0xfc1f0000 == 0x801e0000 and key in offsets:
                write(pos, (word & 0x03ff0000) | 0x38000000 | offsets[key])
                used.add(key)
        assert used == set(offsets)

    # Payload guard: "bl 1f; 1: mflr 12; ...; lwz 11,0x1234(12)". Point the
    # load at a final marker so a truncated payload takes the original path.
    for k in range(0, 32, 4):
        if read(k) == 0x7d8802a6 and read(k+12) == 0x816c1234:
            write(k+12, 0x816c0000 | (len(data) - k))
            data.extend(b'Amp3')
            break
    return bytes(data), entries[0], symbols


def payload(name, mode='', addr=0, key=PPU):
    paths = compile_objects(name, mode, addr)
    with ExitStack() as stack:
        objects=[ELFFile(stack.enter_context(path.open('rb'))) for path in paths]
        data,entry,syms=link(*objects)
        # Only rewrite absolute ba/bla instructions in the assembler adapter.
        # The position-independent C text and constant pools are unchanged.
        if key==BASE:
            image=bytearray(data)
            found=0
            for off in range(0,objects[0].get_section_by_name('.text').data_size,4):
                w=struct.unpack_from('>I',data,off)[0]
                if (w&0xfc000002)!=0x48000002:continue
                target=w&0x03fffffc
                if w&1: new=site(key,target)
                else:
                    resume=RESUME.get(name,addr)
                    assert target==resume+(28 if name=='preview' else 4)
                    new=site(key,resume)+(target-resume)
                struct.pack_into('>I',image,off,0x48000002|new|(w&1))
                found+=1
            assert found==EXPECTED_BRANCHES.get(name,1)
            data=bytes(image)
        return data,entry,syms


def block(addr,data):
    return [('calloc',addr,len(data)//4)]+[('be32',0,v) for v, in struct.iter_unpack('>I',data)]

def save(key,title,note,rows,base_rows):
    p=ROOT/'dist'/'RPCS3'
    p.mkdir(parents=True,exist_ok=True)
    lines=['Version: 1.2','',PPU+':',f'  "{title}":','    Games:','      "Amplitude":','        NPUB31810: [ All ]','    Author: "DanTheMan827"',f'    Notes: "{note}"',f'    Patch Version: {PATCH_VERSION}','    Patch:']
    for t,a,v in rows:
        val=str(v) if t=='calloc' else f'0x{v:08x}'
        lines.append(f'      - [ {t}, 0x{a:08x}, {val} ]')
    write_ps3(p/(key+'.yml'),chr(10).join(lines)+chr(10),base_rows)
    print('PS3',key,len(rows),'entries')

STATIC = {'loose': loose3, 'resources': resources3, 'text_dta': text3}
PREVIEW = 0xc1610
REGISTER = 0x70ceac
# Song select, ahead of the world list call (clrldi r4,r4,32).
REFRESH = 0x7eaf58
# DataResource loader call to the source/compiled resolver.
TEXT_DTA = 0x16a4b4
HOOKS = (('preview',PREVIEW), ('registration',REGISTER), ('refresh',REFRESH), ('text_dta',TEXT_DTA))
RESUME = {'registration':REGISTER,'preview':PREVIEW,'refresh':REFRESH,'text_dta':TEXT_DTA}
# Absolute branches in each adapter: resumes plus bla bridge calls.
EXPECTED_BRANCHES = {'registration':17,'refresh':18,'text_dta':8,'preview':1}
UI = [('speed','SET_SPEED',0x7eae9c,0x93fd001c),
      ('wrap','SET_WRAP',0x7eaea0,0x3860006c)]

def custom_rows(keys, images):
    # Fixed branch edits precede RPCS3 allocations. Each contiguous calloc
    # block has its own hook address and an exact count of zero-offset writes.
    rows = [('be32',a,v) for k in keys if k in STATIC for a,_,v in STATIC[k]]
    for key,site in HOOKS:
        if key in keys:
            rows.extend(block(site,images[key]))
    addresses = [a for _,a,_ in rows if a]
    assert len(addresses)==len(set(addresses))
    return rows

def all_patches(elf=None):
    keys=enabled('ps3')
    if elf:
        b=read_ps3(elf)
        key=identity(b)
        expected=[(REGISTER,0x90780074),(REFRESH,0x78840020),(REFRESH+4,0x807f790c),(REFRESH+8,0x4bf247c5),
                  (TEXT_DTA,0x4bfc1161)]+[(a,w) for k,m,a,w in UI]+[(a,w) for k in keys if k in STATIC for a,w,v in STATIC[k]]
        for a,w in expected:
            assert struct.unpack_from('>I',b,site(key,a)-0x10000)[0]==w
        if 'preview' in keys:
            pos=site(key,PREVIEW)-65536
            assert b[pos:pos+28].hex()=='4800502160000000806300083063fff8786400208064000060640000'
            assert b[pos+0x5020:pos+0x5024].hex()=='4e800020'
    def custom(key):
        images={k:payload(k,key=key)[0] for k in keys if k in dict(HOOKS)}
        return translate(key,custom_rows(keys,images))
    if keys:
        save('custom_songs','Load Loose Files',note(keys),custom(PPU),custom(BASE))
    else:
        (ROOT/'dist/RPCS3/custom_songs.yml').unlink(missing_ok=True)
    for k,mode,a,_ in UI:
        def ui(key):return block(site(key,a),payload('scroll',mode,a,key)[0])
        title,desc=('Song Select - Faster animation','50 ms per step.') if k=='speed' else ('Song Select - Wrap at both ends','Enables the native wrap flag.')
        save(k,title,desc,ui(PPU),ui(BASE))
