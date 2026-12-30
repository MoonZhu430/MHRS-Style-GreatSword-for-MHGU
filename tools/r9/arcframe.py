"""Spawn frame of each new arc: same blade phase, in the arc's own frame, as in a cue that is already in use."""
from fit import *
PH=lambda uid,b,f:(lambda l:math.degrees(math.atan2(l[2],l[1])))(ap(T(eul(PL[uid][4:7],(1,2,0))),b(f)))
ref={2:PH(2,bl(102)[0],35),3:PH(3,bl(105)[0],45),0:nat[0],1:nat[1]}; print({k:round(v) for k,v in ref.items()})
for m,uid,f0,f1 in ((152,1,2,30),(152,3,40,88),(154,3,0,50),(183,3,7,40),(105,3,40,56),(117,3,96,112),(195,3,50,62),(366,3,44,54),(196,3,31,41),(360,3,44,54),(197,3,68,76),(161,2,44,55),(198,0,26,44),(199,0,46,60),(200,0,20,32),(200,0,52,72),(381,0,44,56),(363,0,26,38),(201,1,56,76),(202,1,36,56),(349,1,36,42),(203,1,78,96)):
    b,c=bl(m); r=sorted((abs((PH(uid,b,f)-ref[uid]+180)%360-180),f) for f in range(f0,min(f1,c.frames-1))); print(m,uid,[(round(x),f) for x,f in r[:3]])
