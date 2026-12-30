import sys,struct,json,re
import chain as c
fd=c.fd;d=c.d
# find every RSZ block, index actions by v0_ID
A={}
pos=0
while (p:=d.find(b'RSZ\0',pos))>=0:
    pos=p+4
    try:o,_=fd.parse_rsz(d,p)
    except Exception as e: print('ERR',hex(p),repr(e)[:100]); continue
    for x in o:
        f=x.get('fields') or {}
        for k in ('v0_ID','v0'):
            if k in f and 'Action' in x['type']: A.setdefault(int(f[k]) if str(f[k]).isdigit() else f[k],[]).append(x)
print('actions',len(A))
for i in map(int,sys.argv[1:]):
    n=c.nodes[i]; print('##',i,n['name'])
    for a in n['actions'][0]:
        for x in A.get(a,[])[:1]:
            t=x['type'].split('.')[-1].replace('PlayerFsm2Action','')
            f={k:v for k,v in x['fields'].items() if k not in('v0_ID','v0','v1_ID') and v not in(0,0.0,'',[])}
            print('   ',t,str(f)[:330])
        if a not in A: print('    ? ',a)
