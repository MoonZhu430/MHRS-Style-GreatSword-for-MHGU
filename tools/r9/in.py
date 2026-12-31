"""Incoming transitions of the given nodes."""
import sys, chain as c
want={int(a) for a in sys.argv[1:]}
for i,n in enumerate(c.nodes):
    for k,t in enumerate(n['states'][0]):
        if c.ids.get(t) in want: print(c.ids[t],'<-',i,n['name'],'|',c.cond(n['states'][1][k])[:230])
    for j,cs in enumerate(n['children'][0]):
        if c.ids.get(cs) in want: print(c.ids[cs],'child of',i,n['name'])
