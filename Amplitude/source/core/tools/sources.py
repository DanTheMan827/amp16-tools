"""Source selection shared by payload builds and host tests."""
def c_sources(platform, feature):
    if platform not in ('ps3', 'ps4'):
        raise ValueError(platform)
    if feature == 'registration':
        sources = ('registration.c', f'{platform}/scan.c', f'{platform}/io.c')
        return sources + ('ps4/pfs.c',) if platform == 'ps4' else sources
    if platform == 'ps4' and feature == 'text_dta':
        return ('ps4/dta.c',)
    if feature == 'preview':
        return ('preview.c',)
    if feature in ('scroll', 'wrap', 'speed'):
        return ('scroll.c',)
    raise ValueError(feature)
