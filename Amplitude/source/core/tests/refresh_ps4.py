"""Song list refresh with the shared C on the host: additions, metadata
changes, removals, an incomplete listing and an empty folder. Built with
AddressSanitizer so a wrong reference count or free fails the test."""
import os, struct, subprocess, tempfile
from pathlib import Path
from tools.sources import c_sources

def record(num,kind,name):
    encoded=name.encode()
    size=(16+len(encoded)+1+7)&~7
    return (struct.pack('<IIII',num,kind,len(encoded),size)+encoded).ljust(size,b'\0')

def block(data):
    return data.ljust(65536,b'\0')

sources=[str(Path('src')/s) for s in c_sources('ps4','registration')]
subprocess.run(['gcc','-DAMP_PS4','-DHOST','-O1','-g','-fsanitize=address,undefined',
                '-fno-sanitize-recover=all',*sources,'tests/registration_ps4.c',
                '-o','build/mock_refresh'],check=True)
template=(Path('tests/fixture/ps4/custom_songs/sample/sample.moggsong')).read_text()

with tempfile.TemporaryDirectory(dir='build') as tmp:
    tmp=Path(tmp).resolve()
    def tree(step,songs):
        """songs: name -> title. Returns the root and a PFS listing."""
        root=tmp/f'step{step}'
        listing=b''
        for i,(name,title) in enumerate(songs.items()):
            folder=root/'ps4/custom_songs'/name
            folder.mkdir(parents=True)
            for ext in ('mogg','mid'):(folder/f'{name}.{ext}').write_bytes(b'')
            (folder/f'{name}.moggsong').write_text(template.replace('"Sample"',f'"{title}"'))
            listing+=record(10+i,4,name)
        listing_file=root/'listing.bin'
        root.mkdir(parents=True,exist_ok=True)
        listing_file.write_bytes(block(listing) if listing else b'')
        return root,listing_file
    boot,boot_list=tree(0,{'alpha':'Alpha','beta':'Beta'})
    steps=[tree(1,{'alpha':'Alpha','beta':'Beta'}),
           tree(2,{'alpha':'Alpha Two','gamma':'Gamma'}),
           tree(3,{'gamma':'Gamma'}),
           tree(4,{})]
    # Step 3 ends with a malformed record: nothing may be removed.
    broken=steps[2][1]
    broken.write_bytes(block(record(1,4,'gamma')+struct.pack('<IIII',7,4,6,0xffffffff)+b'broken'))
    env=dict(os.environ,APP0=str(boot),PFS_INPUT=str(boot_list),REFRESH_STEPS=str(len(steps)),
             ASAN_OPTIONS='detect_leaks=0')
    for i,(root,listing) in enumerate(steps,1):
        env[f'APP0_{i}']=str(root)
        env[f'PFS_INPUT_{i}']=str(listing)
    log=subprocess.check_output(['build/mock_refresh'],env=env,text=True,timeout=20)
    state={int(l.split()[1]):l.split(None,2)[2] for l in log.splitlines() if l.startswith('STATE')}
    assert state[1]=='world WETWARE ALPHA BETA unlock ALLTHETIME=song_allthetime ALPHA=Alpha BETA=Beta '\
                   'campaign WETWARE ALPHA BETA refs 1 1 1',state[1]
    assert state[2]=='world WETWARE ALPHA GAMMA unlock ALLTHETIME=song_allthetime ALPHA=Alpha Two GAMMA=Gamma '\
                   'campaign WETWARE ALPHA GAMMA refs 1 1 1',state[2]
    assert state[3]==state[2].replace('ALPHA=Alpha Two','ALPHA=Alpha Two'),state[3]
    assert state[4]=='world WETWARE unlock ALLTHETIME=song_allthetime campaign WETWARE refs 1',state[4]
    assert log.count('song list unchanged')==1 and log.count('song list updated')==2,log
    assert 'alpha: metadata changed, updated' in log and 'BETA: folder removed or invalid' in log,log
    assert 'scan incomplete, keeping current songs' in log,log
    print('Refresh additions, updates, removals and incomplete scans OK')
