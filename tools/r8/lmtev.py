"""LMT v67 motion events: per group [(frame, set of remapped ids, duration)]."""
import sys,struct
from pathlib import Path
R=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(R/'refs/MHGU-Rise-Style-Hammer/06_tools'),str(R/'tools/r1')]
import arc_tool as a
def lmt(p,name='player/mot/w00/w00'):
    d,v,e=a.read_entries(str(p)); return a.unpack_one(d,next(x for x in e if x['name'].replace('\\','/')==name and x['hash']==0x76820d81))[0]
def events(d,i):
    o=struct.unpack_from('<I',d,8+4*i)[0]
    if not o: return None
    ev=struct.unpack_from('<I',d,o+0x34)[0]; fr=struct.unpack_from('<I',d,o+8)[0]
    if not ev: return fr,None
    out=[]
    for g in range(4):
        rm=struct.unpack_from('<32H',d,ev+72*g); n,p=struct.unpack_from('<2I',d,ev+72*g+64); t=0; l=[]
        for k in range(n):
            b,f=struct.unpack_from('<2I',d,p+8*k)
            if b: l.append((t,[rm[q] for q in range(32) if b>>q&1],f))
            t+=f
        out.append(l)
    return fr,out
NATIVE='H:/Windows-MHGUXX-Relink/data/romfs/nativeNX/arc/player/quest/w00.arc'; OURS=R/'build/RiseGreatSword/romfs/nativeNX/arc/player/quest/w00.arc'
