"""Match GU's own great sword clips against Rise's by mean bone rotation difference."""
import sys; from pathlib import Path; sys.path[:0]=[str(Path(__file__).resolve().parent)]
from arcs import *
nd=lmt(NATIVE); od=d
def q(c,b,f): return qnorm(at(c.t[b,0],f,1)) if (b,0) in c.t else BONES[BONE_MAP[b]]['quat']
def diff(a,b,n,m):
    s=0;k=0
    for i in range(7):
        x,y=(n-1)*i/6,(m-1)*i/6
        for j in (0,1,2,5,6,9,10,14,15,17,18): s+=2*math.degrees(math.acos(min(1,abs(dot(q(a,j,x),q(b,j,y)))))); k+=1
    return s/k
O={}
for m,sl in enumerate(slot):
    if sl:
        try: O[m]=Clip(od,sl)
        except Exception as e: print('skip',m,e)
rep=set(slot)
for s in range(256):
    o=struct.unpack_from('<I',nd,8+4*s)[0]
    if not o: continue
    try: c=Clip(nd,s)
    except Exception as e: print(s,'?',e); continue
    r=sorted((diff(c,x,c.frames,x.frames),m) for m,x in O.items())[:2]
    print('GU %d fr=%d -> Rise %d fr=%d diff %.1f (next %d %.1f)%s'%(s,c.frames,r[0][1],O[r[0][1]].frames,r[0][0],r[1][1],r[1][0],' SLOT-REPLACED' if s in rep else ''))
