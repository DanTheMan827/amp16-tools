"""Use the target C preprocessor as the single source of feature settings."""
from pathlib import Path
import os, subprocess, sys

SWITCHES = {
    'registration': 'AMP_REGISTER_SONGS',
    'loose': 'AMP_LOOSE_FILES',
    'preview': 'AMP_SKIP_EMPTY_EVENTS',
    'resources': 'AMP_SOURCE_RESOURCES',
    'text_dta': 'AMP_TEXT_DTA',
    'refresh': 'AMP_REFRESH_SONGS',
}

def enabled(platform):
    header = Path(__file__).resolve().parents[1]/'src/features.h'
    compiler = ([sys.executable,'-m','ziglang','cc','-target','powerpc-freestanding-none']
                if platform == 'ps3' else [os.environ.get('CC','gcc')])
    args = compiler + ['-E','-P','-x','c','-DAMP_'+platform.upper(),'-include',str(header),'-']
    values = subprocess.check_output(args, input='\n'.join(SWITCHES.values())+'\n', text=True).split()
    if len(values)!=len(SWITCHES) or any(v not in ('0','1') for v in values):
        raise ValueError('Set each src/features.h switch to exactly 0 or 1')
    result = tuple(k for k,v in zip(SWITCHES,values) if v=='1')
    if 'refresh' in result and 'registration' not in result:
        raise ValueError('AMP_REFRESH_SONGS needs AMP_REGISTER_SONGS')
    print(platform, 'Load Loose Files', ', '.join(result) or 'omitted')
    return result

def note(keys):
    if set(keys)==set(SWITCHES):
        return 'Loads game data that has been unpacked from .hdr/ark files and adds the ability to load loose songs from a new `custom_songs` directory, rescanned each time the song select opens.  This also allows loading of certain resources directly rather than needing to be serialized ahead of time.'
    labels = {'registration':'song registration','loose':'loose files',
              'preview':'empty event guard','resources':'source resources','text_dta':'text DTA',
              'refresh':'song list refresh'}
    return 'Includes '+', '.join(labels[k] for k in keys)+'.'+(' Requires extracted assets.' if 'loose' in keys else '')
