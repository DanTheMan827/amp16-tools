"""Produce release archives from the generated patches and project sources."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from source.core.tools.version import PATCH_VERSION as VERSION

ROOT = Path(__file__).resolve().parent
DEST = ROOT/'build/dist'
FILES = ('RPCS3/Amplitude.yml','shadPS4/Amplitude.xml','GoldHEN/CUSA02480.xml')
PROJECT = ('Makefile','config.mk.example','.gitignore','README.md','requirements.txt',
           '.github/workflows/build-patches.yml','build.py','combine_rpc.py','package.py')


def archive(kind, files):
    output = DEST/f'Amplitude_{kind}_{VERSION}.zip'
    tmp = output.with_suffix('.tmp')
    with ZipFile(tmp, 'w') as z:
        for name, data in sorted(files.items()):
            info = ZipInfo('Amplitude/'+name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(tmp) as z:
        assert z.testzip() is None
    tmp.replace(output)
    print(output)


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    files = {'patches/'+name:(ROOT/'build/patches'/name).read_bytes() for name in FILES}
    archive('Patches',files)
    for name in PROJECT:
        files[name]=(ROOT/name).read_bytes()
    for path in (ROOT/'source').rglob('*'):
        rel=path.relative_to(ROOT)
        if not path.is_file() or {'build','dist','__pycache__'}.intersection(rel.parts):
            continue
        if path.suffix not in ('.py','.c','.h','.S','.ld','.md','.txt'):
            if 'fixture' not in rel.parts or path.suffix not in ('.mid','.mogg','.moggsong'):
                continue
        files[rel.as_posix()]=path.read_bytes()
    files['SHA256SUMS']=''.join(f'{sha256(data).hexdigest()}  {name}\n'
                                 for name,data in sorted(files.items())).encode()
    archive('Source_and_Patches',files)


if __name__=='__main__':
    main()
