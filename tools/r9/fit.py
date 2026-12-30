"""Arc number and spawn frame for the switch-skill swings (method: tools/r8/arcs.py)."""
import sys; from pathlib import Path; sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'r8')]
from arcs import *
nd=lmt(NATIVE); PL={u[0]:v for n,v,u,*_ in pel.rows((R/'build/R8/raw/w00_000_5a525c16.bin').read_bytes())}
nat={}
for uid,sl,f in ((0,106,44),(1,107,91),(2,151,28),(20,145,24),(10,132,40)):
    c=Clip(nd,sl); l=ap(T(eul(PL[uid][4:7],(1,2,0))),blade(c,f)); nat[uid]=math.degrees(math.atan2(l[2],l[1]))
print('native phase',{k:round(v) for k,v in nat.items()},'uids',sorted(PL)[:40])
W=((195,46,68),(366,38,58),(196,28,42),(360,40,55),(197,60,82),(198,26,50),(199,24,60),(200,24,72),(381,44,58),(363,26,40),(201,56,76),(202,32,56),(349,38,43),(203,74,100),(161,44,82),(146,78,100))
for m,f0,f1 in W:
    b,c=bl(m); f1=min(f1,c.frames-3); sp=[(ang(b(f),b(f+1)),f) for f in range(f0-6,f1)]; pk=max(sp)[1]; N=swing(b,pk-2,pk+2)
    r=[]
    for uid in (0,1,2,3,4,10,20):
        M=eul(PL[uid][4:7],(1,2,0)); n=ap(M,(1,0,0)); r.append((round(math.degrees(math.acos(max(-1,min(1,dot(n,N)))))),uid))
    r.sort(); uid=r[0][1]; M=T(eul(PL[uid][4:7],(1,2,0))); ph=[(f,round(math.degrees(math.atan2(*(ap(M,b(f))[k] for k in (2,1)))))) for f in range(pk-10,pk+6,2)]
    print(m,'peak f%d %.0fdeg/f'%(pk,max(sp)[0]),'N',[round(x,2) for x in N],'best',r[:4],'phase',ph)
