from tools.sources import c_sources
import runpy, subprocess,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
if not __debug__:raise SystemExit("Enable assertions")
from tools.features import enabled
ps3=enabled('ps3')
if 'registration' in ps3:
    runpy.run_path('tests/registration_ps3.py')
if 'refresh' in ps3:
    runpy.run_path('tests/refresh_ps3.py')
if 'text_dta' in ps3:
    runpy.run_path('tests/dta_ps3.py')
if 'registration' in enabled('ps4'):
    sources=[str(Path('src')/s) for s in c_sources('ps4','registration')]
    subprocess.run(['gcc','-DAMP_PS4','-DHOST','-O2',*sources,
                    'tests/registration_ps4.c','-o','build/mock'], check=True)
    runpy.run_path('tests/pfs.py')
    if 'refresh' in enabled('ps4'):
        runpy.run_path('tests/refresh_ps4.py')
runpy.run_path('tests/hooks.py')
runpy.run_path('tests/features.py')
runpy.run_path('tests/dta.py')
runpy.run_path('tests/refresh_hook_ps4.py')
