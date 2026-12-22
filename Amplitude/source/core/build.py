"""Run from Python 3.10+. See README for platform prerequisites."""
import argparse, zipfile
from pathlib import Path
def read_ps4(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:return z.read('eboot.bin')
    return Path(path).read_bytes()
if __name__=='__main__':
    if not __debug__:raise SystemExit('Please enable Python assertions')
    p=argparse.ArgumentParser()
    p.add_argument('platform',choices=['all','ps3','ps4','100','101'],default='all',nargs='?')
    p.add_argument('--elf')
    p.add_argument('--v100')
    p.add_argument('--v101')
    a=p.parse_args()
    if a.platform in ('all','ps3'):
        from tools import ps3
        ps3.all_patches(a.elf)
    if a.platform!='ps3':
        from tools import ps4
        images={k:read_ps4(v) for k,v in [('01.00',a.v100),('01.01',a.v101)] if v}
        ps4.all_patches([v for v in ps4.VERS if a.platform in ('all','ps4','10'+v[-1])],images)
