"""Confirm that disabled components leave no patch writes behind."""
from itertools import combinations
from tools import ps3, ps4
from tools.features import SWITCHES

ppc={'preview':b'PPPP','registration':b'RRRR','refresh':b'FFFF','text_dta':b'TTTT'}
x86={name:[(0xa00000+i,b'x')] for i,name in enumerate(ps4.REGIONS)}
for n in range(len(SWITCHES)+1):
    for keys in combinations(SWITCHES,n):
        rows=ps3.custom_rows(keys,ppc)
        assert {a for op,a,v in rows if op=='be32' and a}=={
            a for k in keys if k in ps3.STATIC for a,_,v in ps3.STATIC[k]}
        assert {a for op,a,v in rows if op=='calloc'}=={a for k,a in ps3.HOOKS if k in keys}
        for v in ps4.VERS:
            groups=ps4.make_groups(v,keys,x86)
            assert set(groups)==({'speed','wrap','custom_songs'} if keys else {'speed','wrap'})
            if keys:
                assert groups['custom_songs'][2]==[
                    write for k in keys if k!='refresh'
                    for write in (x86[k] if k in x86 else ps4.simple4[v,k][2])]
print(f'All {2**len(SWITCHES)} feature combinations grouped correctly')
