"""Windows in which a Rise move accepts a silkbind: CmdType 37 (ZL+X), 38 (ZL+A), 197 (ZL+X in a charge)."""
import re, sys
from pathlib import Path
import chain as c
def win(i):
    n=c.nodes[i]; out={}
    for k,t in enumerate(n['states'][0]):
        s=c.cond(n['states'][1][k]); m=re.search(r'CmdType=(37|38|196|197)\b',s)
        if not m or m[1]=='196': continue
        g=lambda x:(lambda q:int(float(q[1])) if q else 0)(re.search(x+r'=([\d.]+)',s))
        out.setdefault((m[1],'MR' if 'replaceType=1' in s else 'base'),set()).add((g('StartFrame'),g('EndFrame'),g('PreFrame'),c.ids.get(t)))
    return out
if __name__=='__main__':
    src=(Path(__file__).resolve().parents[2]/'plugin/src/driver.inc').read_text(encoding='utf8')
    for m in re.finditer(r'\[(DS_\w+)\]\s*=\{\d+,DK_\w+.*?/\* ([\d]+)',src,re.S):
        w=win(int(m[2]))
        if w: print(m[1],m[2],{k:sorted(v) for k,v in w.items()})
    for i in (3947,3910,3983,4002,3861,4199,4198,4226,4207,4208,4044,3975,4028,4029): print(i,win(i))
