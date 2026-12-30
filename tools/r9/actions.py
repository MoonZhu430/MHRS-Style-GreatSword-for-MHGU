"""All actions of GreatSword.motfsm2, including those after the 12 types whose schema has
another version: their end is found where the following objects carry valid action ids."""
import struct,pickle,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent)]
import chain as c
fd,d=c.fd,c.d+bytes(256)
P=0xc3f80; CACHE=fd.HERE.parent/'R9/actions.pkl'
FMT={"Bool":"?","U32":"I","S32":"i","F32":"f","U16":"H","S16":"h","U64":"Q","Object":"I","UserData":"I","Vec3":"4f","Vec4":"4f","Float2":"2f","Quaternion":"4f","Guid":"16B","GameObjectRef":"16B","U8":"B","S8":"b","Color":"4B"}
FMT={k:struct.Struct('<'+v) for k,v in FMT.items()}
def build():
    _,_,oc,ic,uc,_,io,do,uo=struct.unpack_from('<4s5I3Q',d,P)
    T=[struct.unpack_from('<II',d,P+io+8*i) for i in range(ic)]; user={struct.unpack_from('<I',d,P+uo+16*i)[0] for i in range(uc)}
    S=[fd.META[format(t,'x')] for t,_ in T]; off=[int(str(s['crc']),16)!=t[1] for s,t in zip(S,T)]
    ids={a for n in c.nodes for a in n['actions'][0]}
    def one(f,p):
        n=f['align']; p=(p+n-1)//n*n
        if f['type'] in('Resource','String'):
            k,=struct.unpack_from('<I',d,p); p+=4
            if k>2000: raise ValueError
            return d[p:p+2*k].decode('utf-16le','replace').rstrip('\0'),p+2*k
        if f['type']=='Data': return d[p:p+f['size']].hex(),p+f['size']
        x=FMT[f['type']].unpack_from(d,p); return (x[0] if len(x)==1 else x),p+f['size']
    def obj(i,p):
        v={}
        for f in S[i]['fields']:
            if f['array']:
                p=(p+3)//4*4; k,=struct.unpack_from('<I',d,p); p+=4
                if k>1000: raise ValueError
                v[f['name']]=[]
                for _ in range(k): x,p=one(f,p); v[f['name']].append(x)
            else: v[f['name']],p=one(f,p)
        return v,p
    def ident(v): return v.get('v1_ID',v.get('v0_ID'))
    isact=[any(f['name'] in('v0_ID','v1_ID') for f in s['fields']) for s in S]
    def good(i,p,n):
        """how many of the next n actions carry an id that a node uses; the enable byte must be 0/1"""
        k=hit=0
        while k<n and i<ic:
            if i in user or not S[i]['fields']: i+=1; continue
            if off[i]: break
            try: v,p2=obj(i,p)
            except Exception: return -1
            if isact[i]:
                if d[p]>1: return -1
                hit+=ident(v) in ids; k+=1
            i+=1; p=p2
        return hit/k if k else (.5 if d[p]<2 and i<ic and struct.unpack_from('<I',d,(p+4)//4*4)[0] in ids else 0)
    out={}; p=P+do; lost=0; trace=[]
    for i in range(1,ic):
        if i in user or not S[i]['fields']: continue
        sync=off[i]
        if not sync and isact[i]:
            try: v,q=obj(i,p); sync=d[p]>1 or ident(v) not in ids and good(i+1,q,6)<.5
            except Exception: sync=True
            if sync: lost+=1; print('odd',i,S[i]['name'],hex(p),file=sys.stderr)
        if sync:
            v={}
            try: v,_=obj(i,p)
            except Exception: pass
            a=(p+3)//4*4
            if isact[i]: out[ident(v)]=(S[i]['name'].split('.')[-1],dict(v,_partial=True)) if v else out.get(None)
            try: e=obj(i,p)[1]
            except Exception: e=a+8
            r=[(good(i+1,q,6),-abs(q-e),q) for q in range(a+4,a+80)]; b=max(r)
            if b[0]>=.5: trace.append(('SYNC',i,S[i]['name'].split('.')[-1],hex(p),b)); p=b[2]
            elif i>ic-20: break
            else: raise SystemExit('no sync at %d %s %x\n%s\n%s\n%s'%(i,S[i]['name'],p,trace[-5:],[(j,S[j]['name'].split('.')[-1],off[j]) for j in range(i,i+9)],d[p:p+160].hex(' ',4)))
            continue
        try: v,p2=obj(i,p)
        except Exception: raise SystemExit('bad %d %s @%x prev %s'%(i,S[i]['name'],p,trace[-8:]))
        trace.append((i,S[i]['name'].split('.')[-1],hex(p),ident(v) in ids)); p=p2
        if isact[i]:
            out[ident(v)]=(S[i]['name'].split('.')[-1],v)
    end=64+struct.unpack_from('<Q',d,64+24)[0]
    print('actions',len(out),'of',len(ids),'unknown ids',lost,'end',hex(p),'section end',hex(end),file=sys.stderr)
    return out
def load():
    if CACHE.exists(): return pickle.loads(CACHE.read_bytes())
    o=build(); CACHE.write_bytes(pickle.dumps(o)); return o
def of(i): return [load_.get(a,('?',{'id':a})) for a in c.nodes[i]['actions'][0]]
load_=load()
def show(i):
    print('##',i,c.nodes[i]['name'])
    for t,f in of(i):
        g={k.split('_',1)[-1].strip('_'):(round(v,3) if isinstance(v,float) else v) for k,v in f.items() if k not in('v0_ID','v1_ID') and v not in(0,0.0,'',[],False)}
        print('    ',t.replace('PlayerFsm2Action',''),str(g)[:300])
if __name__=='__main__':
    for a in sys.argv[1:]: show(int(a))
