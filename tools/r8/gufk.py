"""Sample GU w00.lmt clips and get the blade in hunter space (Rise bone lengths, same joint set)."""
import sys,struct,math,functools
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent)]
from lmtev import lmt,NATIVE,OURS,R
sys.path[:0]=[str(R/'tools/r1'),str(R/'tools/r3'),str(R/'tools/r2')]
from rise_motion import MotionList,qmul,qrotate,qnorm
from build_gs_motions import BONE_MAP
RM=MotionList(Path(r'G:\natives\STM\player\mot\plw_GreatSword_100.motlist.528').read_bytes())
BONES={b['name']:b for b in RM.bones}
PAR={k:next((j for j,n in BONE_MAP.items() if n==RM.bones[BONES[v]['parent']]['name']),None) for k,v in BONE_MAP.items() if k}
CODECS=set()
def s14(v): return v-16384 if v>=8192 else v
def track(d,t):
    typ,us,jt,bone=d[t:t+4]; size,ptr=struct.unpack_from('<2I',d,t+8); basis=struct.unpack_from('<4f',d,t+16); bnd=struct.unpack_from('<I',d,t+32)[0]
    CODECS.add((typ,us,size>0))
    if not size: return us,bone,[(0,basis)]
    m,a=(struct.unpack_from('<4f',d,bnd),struct.unpack_from('<4f',d,bnd+16)) if bnd else (None,None)
    ks=[];f=0
    def bi(v,n,j): return (v-8)/((1<<n)-16)*m[j]+a[j]
    st={1:12,2:12,3:16,4:8,5:4,6:8,7:4,11:4,12:4,13:4,14:6,15:5}[typ]
    for i in range(size//st):
        b=d[ptr+st*i:ptr+st*i+st]; w=int.from_bytes(b,'little')
        if typ==4: v=[bi(w>>16*j&65535,16,j) for j in range(3)]+[1]; dt=w>>48
        elif typ==5: v=[bi(w>>8*j&255,8,j) for j in range(3)]+[1]; dt=w>>24
        elif typ==6: v=[s14(w>>s&16383)/4096 for s in (42,28,14,0)]; dt=w>>56
        elif typ in (7,14,15):
            n={7:7,14:11,15:9}[typ]; v=[bi(w>>n*j&((1<<n)-1),n,j) for j in range(4)]; dt=w>>4*n
        elif typ in (11,12,13):
            v=[0,0,0,bi(w>>14&16383,14,3)]; v[typ-11]=bi(w&16383,14,typ-11); dt=w>>28
        else: v=list(struct.unpack('<3f',b[:12]))+[1]; dt=struct.unpack('<I',b[12:16])[0] if st==16 else 1
        ks.append((f,v)); f+=dt
    return us,bone,ks
def at(ks,f,rot):
    for i in range(len(ks)-1,-1,-1):
        if ks[i][0]<=f: break
    if i+1>=len(ks): return ks[i][1]
    (f0,a),(f1,b)=ks[i],ks[i+1]; t=(f-f0)/max(1,f1-f0)
    if rot and sum(x*y for x,y in zip(a,b))<0: b=[-x for x in b]
    return [x+(y-x)*t for x,y in zip(a,b)]
class Clip:
    def __init__(s,d,i):
        o=struct.unpack_from('<I',d,8+4*i)[0]; tr,tc=struct.unpack_from('<2I',d,o); s.frames=struct.unpack_from('<I',d,o+8)[0]; s.t={}
        for k in range(tc): u,b,ks=track(d,tr+0x24*k); s.t[b,u]=ks
    def norms(s): return max(abs(math.sqrt(sum(x*x for x in v))-1) for (b,u),ks in s.t.items() if u in(0,3) for _,v in ks)
    def joint(s,j,f):
        def loc(b):
            q=qnorm(at(s.t[b,0],f,1)) if (b,0) in s.t else BONES[BONE_MAP[b]]['quat']
            if b==0: p=at(s.t[0,1],f,0)[:3] if (0,1) in s.t else (0,100,0)
            else: p=[100*x for x in BONES[BONE_MAP[b]]['pos']]
            return p,q
        ch=[]
        while j is not None: ch.append(j); j=PAR.get(j) if j else None
        if ch[-1]!=0: ch.append(0)
        P,Q=(0,0,0),(0,0,0,1)
        for b in reversed(ch):
            p,q=loc(b); r=qrotate(Q,p); P=tuple(x+y for x,y in zip(P,r)); Q=qnorm(qmul(Q,q))
        # root heading and travel, relative to clip start
        if (255,3) in s.t: y=qnorm(at(s.t[255,3],f,1)); P=qrotate(y,P);Q=qmul(y,Q)
        if (255,4) in s.t: r=at(s.t[255,4],f,0); P=tuple(P[k]+r[k] for k in range(3))
        return P,Q
