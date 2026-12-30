"""Rise great sword sound banks: media table, event table (read-only)."""
import struct
from pathlib import Path
W=Path('G:/natives/STM/sound/Wwise'); EV=Path('G:/natives/STM/Sound/Asset/Pl/Pl_Wp/G_Swd/EventList')
def chunks(d):
    o=0; r={}
    while o+8<=len(d):
        k,n=struct.unpack_from('<4sI',d,o); r[k]=d[o+8:o+8+n]; o+=8+n
    return r
def media(name):
    c=chunks((W/(name+'.bnk.2.X64')).read_bytes())
    return {m:c[b'DATA'][s:s+n] for m,s,n in struct.iter_unpack('<III',c[b'DIDX'])} if b'DIDX' in c else {}
def wel(path):
    d=Path(path).read_bytes(); n,=struct.unpack_from('<I',d,512); assert len(d)==516+62*n,(len(d),n)
    return [struct.unpack_from('<II',d,516+62*i) for i in range(n)]
