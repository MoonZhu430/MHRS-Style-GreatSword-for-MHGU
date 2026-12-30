"""Compact edges of the given nodes (no silkbinds)."""
import sys, struct, re
import chain as c
CMD={1:'A',2:'X',4:'XA',6:'BLOWKEY',139:'FX',24:'B',18:'Xup',8:'WALK'}
def edges(i):
    n=c.nodes[i]; out=[]
    for k,t in enumerate(n['states'][0]):
        s=c.cond(n['states'][1][k]); m=re.search(r'CmdType=(\d+)',s); cmd=int(m[1]) if m else None
        if cmd is not None and cmd not in CMD: continue
        g=lambda x:(lambda q:int(float(q[1])) if q else 0)(re.search(x+r'=([\d.]+)',s))
        x=c.maps.get(n['states'][2][k]); tm=struct.unpack_from('<IIfff',c.d,c.at+36*x)[1:] if x is not None and x<c.size else (0,0,0,0)
        j=c.ids.get(t); out.append((CMD.get(cmd,s.split()[0]),j,g('StartFrame') or g('CkFrame'),g('EndFrame'),g('PreFrame'),'%x'%tm[0],*(int(v) for v in tm[1:])))
    return out
if __name__=='__main__':
    for a in sys.argv[1:]:
        print(a,c.nodes[int(a)]['name'],'kids',[c.ids.get(k) for k in c.nodes[int(a)]['children'][0]])
        for e in edges(int(a)): print('    ',*e)
