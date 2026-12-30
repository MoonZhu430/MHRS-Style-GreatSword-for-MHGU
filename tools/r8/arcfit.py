"""Check that GU's slash-arc rotations equal the blade's swing plane; find Euler order + local axes."""
import sys,itertools; from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent)]
from gufk import *
import pel
def mul(a,b): return tuple(sum(a[3*i+k]*b[3*k+j] for k in range(3)) for i in range(3) for j in range(3))
def T(a): return tuple(a[3*j+i] for i in range(3) for j in range(3))
def ap(a,v): return tuple(sum(a[3*i+k]*v[k] for k in range(3)) for i in range(3))
def ax(k,deg):
    c,s=math.cos(math.radians(deg)),math.sin(math.radians(deg))
    return {0:(1,0,0,0,c,-s,0,s,c),1:(c,0,s,0,1,0,-s,0,c),2:(c,-s,0,s,c,0,0,0,1)}[k]
def eul(r,order):   # order: axes from outermost to innermost
    m=(1,0,0,0,1,0,0,0,1)
    for k in order: m=mul(m,ax(k,r[k]))
    return m
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def nn(v):
    l=math.sqrt(dot(v,v)) or 1; return tuple(x/l for x in v)
def blade(c,f): return qrotate(c.joint(8,f)[1],(0,0,1))
def swing(b,f0,f1):
    """b(f)->dir; returns weighted plane normal over [f0,f1]"""
    n=[0,0,0]; f=f0
    while f<f1:
        x=cross(b(f),b(f+.5)); n=[p+q for p,q in zip(n,x)]; f+=.5
    return nn(n)
if __name__=='__main__':
    d=lmt(NATIVE); P={u[0]:v for n,v,u,*_ in pel.rows((R/'build/R8/raw/w00_000_5a525c16.bin').read_bytes())}
    S=[(0,106,44),(1,107,91),(2,151,28),(20,145,24),(10,132,40)]
    W=[]
    for uid,slot,f in S:
        c=Clip(d,slot); b=lambda t:blade(c,t); N=swing(b,f-3,f+3); W.append((N,b(f))); print(uid,'normal',[round(x,2) for x in N],'blade@spawn',[round(x,2) for x in b(f)])
    res=[]
    for o in itertools.permutations(range(3)):
        for sg in itertools.product((1,-1),repeat=1):
            for k in range(3):
                for s in (1,-1):
                    e=[tuple(s if i==k else 0 for i in range(3))][0]
                    err=[]; ph=[]
                    for (uid,_,_),(N,B) in zip(S,W):
                        m=eul(P[uid][4:7],o); err.append(math.degrees(math.acos(max(-1,min(1,dot(ap(m,e),N))))))
                        l=ap(T(m),B); ph.append(tuple(round(x,2) for x in l))
                    res.append((sum(err[:4]),o,'XYZ'[k],s,[round(x) for x in err],ph))
    for r in sorted(res)[:6]: print(r)
