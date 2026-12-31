"""Every edge of the FSM nodes named in dr_states against the edges in the table (sword-in-hand moves, no silkbinds)."""
import re
from pathlib import Path
import sys; args=sys.argv[1:]; sys.argv=['x']
import edges as e, chain as c
src=(Path(__file__).resolve().parents[2]/'plugin/src/driver.inc').read_text(encoding='utf8').replace('\r\n','\n')
i=src.index('static const DrState dr_states'); body=src[i:src.index('\n};',i)]
mac={m[1]:m[2] for m in re.finditer(r'#define (DR_E_\w+) (.*?[^\\])\n',src,re.S)}
K={'DC_XA':'XA','DC_A':'A','DC_FX':'FX','DC_X':'X','DC_B':'B'}
for m in re.finditer(r'\[(DS_\w+)\]\s*=\{\d+,DK_(\w+)(.*?)/\* (\d{4})(.*?)(?=\n \[|\Z)',body,re.S):
    t=m[3]+m[5]
    for k,v in mac.items(): t=t.replace(k,v)
    t=re.sub(r'DR_AGAIN\((\d+),(\d+),\w+,\w+,\w+\)',r'{DC_XA,DS_RS1,\1,0,\2,0},{DC_X,DS_V1,\1,0,\2,0},{DC_A,DS_SW1_IN,\1,0,\2,0}',t)
    ours={(K[a],int(f),int(g)) for a,_,f,g in re.findall(r'\{(DC_\w+),(DS_\w+),(\d+),(\d+)',t)}
    ours2={(a,f) for a,f,_ in ours}
    rise={(x[0],x[2],x[3],x[1]) for x in e.edges(int(m[4])) if x[0] in('XA','A','FX','X','B')}
    miss=[(r,c.nodes[r[3]]['name'] if r[3] is not None else '?') for r in sorted(rise) if (r[0],r[1]) not in ours2]
    extra=[o for o in ours if (o[0],o[1]) not in {(r[0],r[1]) for r in rise}]
    if miss or extra: print(m[1],m[4],m[2],'missing',miss,'extra',extra)
