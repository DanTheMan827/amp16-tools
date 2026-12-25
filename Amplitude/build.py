"""Assemble and validate patch files for GNU Make."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import hashlib
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
VERSIONS = ('01.00', '01.01')


def version_groups(src, version, brand):
    qt = brand == 'shadPS4'
    name = 'Amplitude.xml' if qt else 'CUSA02480.xml'
    tree = ET.parse(src/'core/dist'/version/brand/name)
    additions = [src/'unlocks'/brand/('Amplitude_Unlock_All.xml' if qt else name),
                 src/'backer'/brand/('Amplitude_Backer.xml' if qt else name)]
    additions.append(src/'cheats'/brand/'cheats.xml')
    additions.append(src/'intro'/brand/'intro.xml')
    if qt:
        additions.append(src/'unlocks'/brand/'Amplitude_Resolution.xml')
    for path in additions:
        other = ET.parse(path)
        assert other.findtext('TitleID/ID') == 'CUSA02480'
        for node in other.findall('Metadata'):
            if node.get('AppVer') == version:
                if qt and node.get('Name') == 'Unlock All Content':
                    node.set('isEnabled', 'true')
                tree.getroot().append(node)
    # Keep the same option ordering in both loaders.
    if not qt:
        nodes = tree.findall('Metadata')
        nodes.sort(key=lambda n: n.get('Name').startswith('Render Resolution'))
        tree.getroot()[:] = [tree.find('TitleID'), *nodes]
    assert tree.findtext('TitleID/ID') == 'CUSA02480'
    nodes = tree.findall('Metadata')
    assert nodes and all(n.get('AppVer') == version for n in nodes)
    return nodes


LOADERS = {'shadPS4':'Amplitude.xml', 'GoldHEN':'CUSA02480.xml'}


def merge(src, brand, dest):
    name = LOADERS[brand]
    tree = ET.ElementTree(ET.Element('Patch'))
    ET.SubElement(ET.SubElement(tree.getroot(),'TitleID'),'ID').text = 'CUSA02480'
    for version in VERSIONS:
        tree.getroot().extend(version_groups(src, version, brand))
    dest.mkdir(parents=True, exist_ok=True)
    ET.indent(tree)
    tree.write(dest/name, encoding='utf-8', xml_declaration=True)


def validate_ps3(dest):
    import yaml
    from source.core.tools.targets import PPUS, DIFF, BASE, site
    used = {key:set() for key in PPUS}
    for path in (dest/'RPCS3').glob('*.yml'):
        doc = yaml.safe_load(path.read_text())
        assert set(doc) == {'Version', *PPUS}
        groups = doc[PPUS[0]]
        assert groups == doc[PPUS[1]] == doc[PPUS[3]]
        assert len(groups) == 1
        info = next(iter(groups.values()))
        for key in PPUS:
            assert doc[key].keys()==groups.keys()
            detail=next(iter(doc[key].values()))
            assert set(detail['Games']['Amplitude'])=={'NPUB31810','NPEB02398'}
            assert detail['Author']=='DanTheMan827'
            remaining=0
            assert len(detail['Patch'])==len(info['Patch'])
            for (kind,addr,value),(op,a,x) in zip(detail['Patch'],info['Patch']):
                assert kind==op and addr==(site(key,a) if a else 0)
                if addr:
                    assert not remaining and addr not in used[key]
                    assert not set(DIFF).intersection(range(addr,addr+4))
                    used[key].add(addr)
                    if kind=='calloc':
                        assert value==x
                        remaining=value
                    elif a in (0x70964c,0x709724):
                        assert addr+(value&0x3fffffc)-0x4000000==site(key,0x17d304)
                    else: assert value==x
                else:
                    assert kind=='be32' and remaining>0
                    remaining-=1
            assert not remaining

def validate_ps4(dest):
    for version in VERSIONS:
        reference = None
        for brand,name in LOADERS.items():
            tree = ET.parse(dest/brand/name)
            assert tree.findtext('TitleID/ID') == 'CUSA02480'
            assert len(tree.findall('TitleID/ID')) == 1
            assert {m.get('AppVer') for m in tree.findall('Metadata')} == set(VERSIONS)
            groups = {}
            for node in tree.findall('Metadata'):
                assert node.get('AppElf') == 'eboot.bin'
                if node.get('AppVer') != version:
                    continue
                key = node.get('Name')
                assert node.get('AppVer') == version and key not in groups
                if brand == 'shadPS4':
                    assert node.get('isEnabled') == ('true' if key=='Unlock All Content' else 'false')
                touched = {}
                for line in node.iter('Line'):
                    assert line.get('Type') == 'bytes'
                    for i,byte in enumerate(bytes.fromhex(line.get('Value')), int(line.get('Address'),16)):
                        assert i not in touched
                        touched[i] = byte
                assert touched
                groups[key] = touched
            presets = [k for k in groups if k.startswith('Render Resolution')]
            assert len(presets)==8
            assert {'Enable Cheats','Skip Intro','FPS Unlock','Unlock All Content','Automatic Backer Unlock',
                    'Song Select - Faster animation','Song Select - Wrap at both ends'} <= groups.keys()
            unlock = 0x4cb908 if version == '01.00' else 0x4cba78
            assert groups['Unlock All Content'] == {unlock:0x90, unlock+1:0x90}
            for selected in presets:
                occupied = set()
                for k,values in groups.items():
                    if k in presets and k != selected:
                        continue
                    assert occupied.isdisjoint(values), (version,k)
                    occupied.update(values)
            if reference is not None:
                assert groups == reference
            reference = groups
            print(brand,version,len(groups),'verified options')


WORK=ROOT/'build/work'
DEST=ROOT/'build/patches'

def assemble(platform, work=WORK, dest=DEST):
    if platform=='ps4':
        for brand in LOADERS:
            merge(work,brand,dest/brand)
        validate_ps4(dest)
        return
    from combine_rpc import combine
    stage=work/'assembly'
    rpc=stage/'RPCS3'
    if rpc.exists():
        shutil.rmtree(rpc)
    shutil.copytree(work/'core/dist/RPCS3',rpc)
    shutil.copy2(work/'backer/Amplitude_Backer.yml',rpc)
    shutil.copy2(work/'cheats/Amplitude_Cheats.yml',rpc)
    shutil.copy2(work/'intro/Amplitude_Skip_Intro.yml',rpc)
    for path in (work/'unlocks/RPCS3').glob('*.yml'):
        shutil.copy2(path,rpc)
    validate_ps3(stage)
    (dest/'RPCS3').mkdir(parents=True, exist_ok=True)
    combine(rpc,dest/'RPCS3/Amplitude.yml')


def check_inputs(platform,paths):
    # Only verification opens a game executable.
    from source.core.tools.targets import read_ps3
    from source.core.tools.ps4 import VERS

    for i,path in enumerate(paths):
        p=Path(path)
        if not p.is_file():
            sys.exit(f'Missing {p}. Set {("ELF" if platform=="ps3" else ("V100","V101")[i])} in config.mk or on the make command line.')
        raw=read_ps3(p) if platform=='ps3' else p.read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        if platform=='ps4' and digest!=VERS[VERSIONS[i]][-1]:
            sys.exit(f'Unexpected PS4 {VERSIONS[i]} executable: {path}')
        print('Checked',p.name,digest,flush=True)


def verify(platform, paths):
    if platform not in ('ps3','ps4') or len(paths)!=(1 if platform=='ps3' else 2):
        sys.exit('Expected verify ps3 ELF or verify ps4 V100 V101')
    check_inputs(platform,paths)
    paths=[str(Path(p).resolve()) for p in paths]
    args=paths+['-','-'] if platform=='ps3' else ['-']+paths
    flags=['--elf',paths[0]] if platform=='ps3' else ['--v100',paths[0],'--v101',paths[1]]
    # Re-run image-backed checks in isolation. Verification cannot replace
    # any of the release outputs, even when a check fails.
    with tempfile.TemporaryDirectory(dir=ROOT/'build') as tmp:
        work=Path(tmp)/'source'
        dest=Path(tmp)/'patches'
        shutil.copytree(ROOT/'source',work,ignore=shutil.ignore_patterns('build','dist','__pycache__','*.xml','*.yml'))
        for script,params in [('core/build.py',[platform,*flags]),
                              ('cheats/build.py',['--'+platform,*paths]),
                              ('intro/build.py',['--'+platform,*paths]),
                              ('backer/build_backer.py',args),('unlocks/build.py',args)]:
            subprocess.run([sys.executable,str(work/script),*params],check=True)
        assemble(platform,work,dest)
        for f in dest.glob('*/*'):
            if f.read_bytes()!=(DEST/f.relative_to(dest)).read_bytes():
                sys.exit(f'Image-backed output differs for {f.name}')
            print('Verified',f.relative_to(dest))


def main():
    if sys.argv[1:2]==['assemble']:
        return assemble(sys.argv[2])
    if sys.argv[1:2]==['verify']:
        return verify(sys.argv[2],sys.argv[3:])
    # Preserve the previous command line for existing automation.
    parser=argparse.ArgumentParser(description='Build and test using GNU Make')
    for opt in ('elf','v100','v101'):
        parser.add_argument('--'+opt,type=Path)
    parser.add_argument('--out',type=Path,default=ROOT/'rebuilt')
    args=parser.parse_args()
    if args.out.exists():
        parser.error('Choose a new output directory')
    inputs=[f'{k.upper()}={getattr(args,k).resolve()}' for k in ('elf','v100','v101') if getattr(args,k)]
    if bool(args.v100)!=bool(args.v101):
        parser.error('Supply both PS4 versions for verification')
    goals=['check']
    if args.elf: goals.append('verify-ps3')
    if args.v100: goals.append('verify-ps4')
    subprocess.run(['make',*goals,f'PYTHON={sys.executable}',*inputs],cwd=ROOT,check=True)
    shutil.copytree(DEST,args.out)

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    main()
