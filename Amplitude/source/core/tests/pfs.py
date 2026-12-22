"""Replay the OFW 11.52 /app0 PFS sample and run end-to-end host scans."""
import os, shutil, struct, subprocess, tempfile, hashlib
from pathlib import Path
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
from unicorn.x86_const import *
from xml.etree import ElementTree as ET

def record(num,kind,name):
    encoded=name.encode()
    size=(16+len(encoded)+1+7)&~7
    return (struct.pack('<IIII',num,kind,len(encoded),size)+encoded).ljust(size,b'\0')

def block(data):
    assert len(data)<=65536
    return data.ljust(65536,b'\0')

# Reconstruct the 65536-byte Read at offset zero in Enderman_01.00__OFW11.52.log.
# https://github.com/user-attachments/files/24341030/Enderman_01.00__OFW11.52.log
dots=record(7,4,'.')+record(3,5,'..')
hw=dots+b''.join(record(14+i,2,f'filewithaverylongname{i:02}') for i in range(1,41))
assert len(hw)==1648
assert hashlib.sha256(block(hw)).hexdigest()=='bcd29c8f11418ba5d5447f368820616b0fa5cab4e46fb96463bba70b13929bba'

for version in ('01.00','01.01'):
    elf=Path('build')/('10'+version[-1])/'registration/patch.elf'
    addr=int(next(l.split()[0] for l in subprocess.check_output(['nm',elf],text=True).splitlines()
                  if l.endswith(' T pfs_record')),16)
    for brand,file in [('shadPS4','Amplitude.xml'),('GoldHEN','CUSA02480.xml')]:
        u=Uc(UC_ARCH_X86,UC_MODE_64)
        u.mem_map(0x400000,0x800000)
        xml=ET.parse(Path('dist')/version/brand/file)
        group=next(m for m in xml.iter('Metadata') if m.get('Name')=='Load Loose Files')
        for line in group.iter('Line'):
            u.mem_write(int(line.get('Address'),16),bytes.fromhex(line.get('Value')))
        buf,out,sp,stop=0x600000,0x620000,0x640008,0x650000
        u.mem_write(buf,block(hw))
        def invoke(offset):
            u.mem_write(sp,struct.pack('<Q',stop))
            for reg,v in [(UC_X86_REG_RSP,sp),(UC_X86_REG_RDI,buf+offset),
                          (UC_X86_REG_RSI,65536-offset),(UC_X86_REG_RDX,out)]:
                u.reg_write(reg,v)
            u.emu_start(addr,stop,count=1000000)
            assert u.reg_read(UC_X86_REG_RIP)==stop
            return u.reg_read(UC_X86_REG_EAX)
        pos=0
        for i in range(42):
            size=invoke(pos)
            assert size==(24 if i<2 else 40)
            kind,n,ptr=struct.unpack('<IIQ',u.mem_read(out,16))
            assert kind==([4,5][i] if i<2 else 2)
            assert ptr==buf+pos+16 and n==hw[pos+8]
            pos+=size
        assert pos==1648 and invoke(pos)==0
        print(version,brand,'hardware PFS records OK')

with tempfile.TemporaryDirectory(dir='build') as tmp:
    root=Path(tmp).resolve()
    songs=root/'ps4/custom_songs'
    shutil.copytree('tests/fixture/ps4/custom_songs/sample',songs/'sample')
    data=root/'directory.bin'
    def run(raw,*flags):
        data.write_bytes(raw)
        env=dict(os.environ,APP0=str(root),PFS_INPUT=str(data),AMP_NOREPORT='1')
        env.update({f:'1' for f in flags})
        return subprocess.check_output(['build/mock'],env=env,text=True,timeout=5)
    sample=record(55,3,'sample')
    rb=record(1,8,'file')+record(2,4,'sample')
    for raw,flags in [(block(hw+sample),()),(block(rb),('REPEAT',)),(block(rb),('SHORT_READ',)),
                      (block(record(1,8,'x')*2730)+block(rb),()),(rb,())]:
        log=run(raw,*flags)
        assert 'World1 added 1 song' in log and 'already registered' in log,log
        assert 'registered in World1' in log,log
    assert 'invalid PFS' not in run(block(hw))
    # Use an otherwise valid song to detect accidental recursion or a
    # wildcard metadata search. A file entry must not trigger a probe.
    for kind in (2,8):
        assert 'registered in World1' not in run(block(record(1,kind,'sample')))
    folder=songs/'sample'
    meta=folder/'sample.moggsong'
    meta.rename(folder/'other.moggsong')
    assert 'registered in World1' not in run(block(rb))
    (folder/'other.moggsong').rename(meta)
    (songs/'collection').mkdir()
    folder.rename(songs/'collection/sample')
    assert 'registered in World1' not in run(block(record(1,3,'collection')))
    (songs/'collection/sample').rename(folder)
    invalid=sample+struct.pack('<IIII',7,4,6,0xffffffff)+b'sample'
    for raw,flags in [(b'',()),(block(hw),()),(block(record(5,4,'missing')),()),
                      (block(invalid),()),(block(record(1,4,'bad/path')),()),
                      (block(rb),('NO_OPEN',)),(block(rb),('BAD_READ',)),(block(rb),('OVERSIZE',))]:
        log=run(raw,*flags)
        assert 'registered in World1' not in log and 'World1 added 0 song(s)' in log,log
        assert log.count('scan done') == 2,log
    print('Directory discovery, short reads, multiple blocks, duplicates and empty/error scans OK')
