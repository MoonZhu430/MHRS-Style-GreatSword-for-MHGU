import sys,re; sys.argv=[sys.argv[0]]+sys.argv[1:]
import chain as c, os
mm={}
for l in open('H:/MHRS-Style-GreatSword/notes/_tmp_gs_fsm_motion_map.txt',encoding='utf8'):
    m=re.match(r'\s*(\d+) (.*?) :: (.*)',l)
    if m: mm[int(m[1])]=re.findall(r'mot=(\d+)',m[3])
kids={}
for i,n in enumerate(c.nodes): kids.setdefault(n['parent'],[]).append(i)
lo,hi=int(sys.argv[1]),int(sys.argv[2])
for g in range(lo,hi):
    n=c.nodes[g]; print('[%d] %s mot=%s'%(g,n['name'],mm.get(g)),'<-',c.nodes[c.ids[n['parent']]]['name'] if n['parent'] in c.ids else '')
    for k in kids.get(n['id'],[]): 
        if k!=g: print('      ',k,c.nodes[k]['name'],mm.get(k))
