"""The exchanged pairs in the built w00.arc: both present, same length, GU slot is GU's own clip."""
import re,struct,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent)]
from lmtev import lmt,NATIVE,OURS,R
import inspect,lmtev
arc=R/'build/RiseGreatSword/romfs/nativeNX/arc/player/quest/w00.arc'
new,nat=lmt(arc),lmt(NATIVE); co=(R/'build/R8/raw/co_0.lmt').read_bytes()
t=(R/'plugin/src/grip_full.inc').read_text(); arr=lambda n:[int(v) for v in re.search(n+r"\[[^\]]*\]\s*=\s*\{(.*?)\};",t,re.S)[1].split(',') if v.strip()]
S,F=arr('grip_mot_slot'),arr('grip_mot_frames')
fr=lambda d,s:(lambda o:struct.unpack_from('<I',d,o+8)[0] if o else 0)(struct.unpack_from('<I',d,8+4*s)[0])
src=(R/'plugin/src/driver.inc').read_text(encoding='utf8'); pairs=[(int(a),int(b)) for a,b in re.findall(r'\{(\d+),(\d+)\}',re.search(r'dr_same\[\]=\{(.*?)\n\};',src,re.S)[1])]
for m,s in pairs+[(23,4)]:
    a,b,c=fr(new,S[m]),fr(new,s),fr(nat,s); assert a==b==c==F[m] and s not in S,(m,s,a,b,c,F[m])
assert fr(co,28)==59 and fr(new,S[10])==94 and S[10]==275 and S[23]==22
print('ok',len(pairs)+2,'pairs')
