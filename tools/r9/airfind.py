"""Every node that plays one of the motions, with its parents.  python tools/r9/airfind.py 139 140 ..."""
import sys, chain as c, actions as A
want=set(map(int,sys.argv[1:]))
for i,n in enumerate(c.nodes):
    for t,f in A.of(i):
        if 'PlayMotion' in t:
            m=next((v for k,v in f.items() if 'MotionID' in k),None); b=next((v for k,v in f.items() if 'BankID' in k),None)
            if b==100 and m in want:
                p=[];q=i
                while (q:=c.ids.get(c.nodes[q]['parent'])) is not None and len(p)<5: p.append('%d %s'%(q,c.nodes[q]['name']))
                print(m,i,n['name'],'<-',' < '.join(p))
