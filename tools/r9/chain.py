import sys,struct,json
sys.path.insert(0,'H:/MHRS-Style-GreatSword/build/rise_dbg')
import fsm_dump_relaxed as fd
d=open('G:/natives/STM/player/Fsm/GreatSword/GreatSword.motfsm2.43','rb').read()
nodes,_=fd.parse_nodes(d)
C,_=fd.parse_rsz(d,0x11e910); S,_=fd.parse_rsz(d,0x1b3a50); EV,_=fd.parse_rsz(d,0x198110)
ids={}
for i,n in enumerate(nodes): ids.setdefault(n['id'],i)
start,at=struct.unpack_from('<QQ',d,24); cnt,size=struct.unpack_from('<II',d,48)
maps=dict(struct.iter_unpack('<Ii',d[start:start+8*cnt]))
def cond(c):
    if c==0xffffffff or c==-1: return '-'
    t=S if c&0x40000000 else C; i=(c&0x3fffffff)+1
    if i>=len(t): return '?%x'%c
    x=t[i]; f={k:v for k,v in x['fields'].items() if k not in('v0_ID','v1_ID','v0_Enabled','v1_GUID','v0','v1') and v not in (0,0.0,False,'')}
    return x['type'].split('.')[-1].replace('PlayerFsm2','')+' '+' '.join('%s=%s'%(k.split('_',1)[-1],v) for k,v in f.items())
def show(i,depth=0):
    n=nodes[i]; p=ids.get(n['parent']); print('##',i,n['name'],'parent',p,nodes[p]['name'] if p is not None else '')
    if n['children'][0]:
        for k,c in enumerate(n['children'][0]): print('   child',ids.get(c),nodes[ids[c]]['name'] if c in ids else c,'cond',cond(n['children'][2][k]))
    for k,t in enumerate(n['states'][0]):
        m=maps.get(n['states'][2][k]); tm=''
        if m is not None and m<size: 
            tm=struct.unpack_from('<IIfff',d,at+36*m)
            tm='flags=%x end=%.0f start=%.0f blend=%.0f'%tm[1:]
        j=ids.get(t); print('   ->',j,nodes[j]['name'] if j is not None else t,'|',cond(n['states'][1][k]),'|',tm)
if __name__=='__main__':
    for a in sys.argv[1:]: show(int(a))
