"""Slash arcs for the Rise attacks: GU arc uid, spawn frame, tilt (deg about Z) and spin (deg about X), hunter space."""
import sys; from pathlib import Path; sys.path[:0]=[str(Path(__file__).resolve().parent)]
from arcfit import *
import re
t=(R/'plugin/src/grip_full.inc').read_text()
def arr(n): return [int(x) for x in re.search(n+r'\[\d+\]=\{(.*?)\};',t,re.S).group(1).replace('\n','').split(',') if x.strip()]
off,frm,slot,ids=arr('grip_mot_off'),arr('grip_mot_frames'),arr('grip_mot_slot'),arr('grip_ids')
P=[tuple(map(int,x)) for x in re.findall(r'\{'+','.join([r'(-?\d+)']*9)+r'\}',t)]
d=lmt(OURS)
def pose(c,m,f):
    p=P[ids[off[m]+min(int(f),frm[m]-1)]]; j=p[7]
    if j==2: return None
    jp,jq=c.joint(j,f); q=tuple(x/32767 for x in p[3:7]); return jp,jq,p
def Rcs(c,a): return mul(ax(2,c),ax(0,a))
def ang(u,v): return math.degrees(math.acos(max(-1,min(1,dot(u,v)))))
def bl(m,c=None):
    c=c or Clip(d,slot[m])
    def b(f):
        x=pose(c,m,f); return qrotate(qmul(x[1],tuple(v/32767 for v in x[2][3:7])),(0,0,1))
    return b,c
if __name__=='__main__':
    nd=lmt(NATIVE); PL={u[0]:v for n,v,u,*_ in pel.rows((R/'build/R8/raw/w00_000_5a525c16.bin').read_bytes())}
    print('native: phase at spawn, turn still to come, degrees/frame around spawn')
    for uid,sl,f in ((0,106,44),(1,107,91),(2,151,28),(20,145,24),(10,132,40)):
        c=Clip(nd,sl); b=lambda t:blade(c,t); N=swing(b,f-3,f+3); l=ap(T(eul(PL[uid][4:7],(1,2,0))),b(f))
        print(uid,'phase %.0f'%math.degrees(math.atan2(l[2],l[1])),'front %.0f'%math.degrees(math.atan2(*(ap(T(eul(PL[uid][4:7],(1,2,0))),(0,0,1))[k] for k in(2,1)))),[round(ang(b(f+k),b(f+k+1))) for k in range(-6,min(14,c.frames-f-2))])
    for m,f0,f1 in ((102,30,46),(105,40,56),(117,34,46),(117,97,110),(106,48,66),(109,76,100),(107,46,72),(122,45,66),(123,33,42)):
        b,c=bl(m); print('mot',m)
        for f in range(f0,f1,2):
            N=swing(b,f-1.5,f+1.5); print('  f',f,'N',[round(x,2) for x in N],'blade',[round(x,2) for x in b(f)],'deg/f %.0f'%ang(b(f),b(f+1)))
