"""All CLIP43 event tracks of a Rise MOTLIST528: (mid, node, {prop: [(frame, value)]})."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'r2'))
import mhr_hold as m
def val(kind,payload):
    try: return m._decode_value(kind,payload)
    except Exception: return ('raw%x'%kind,payload)
def tracks(data):
    for mid,base in m.motion_base_offsets(data):
        ptr=m._u64(data,base+16+32)
        if not ptr: continue
        for si in range(data[base+116]):
            w=base+m._u64(data,base+ptr+8*si); rel=m._u64(data,w+8)
            if not rel: continue
            c=base+rel
            if m._u32(data,c+4)!=43: continue
            n=m._u32(data,c+12); sec=[m._u64(data,c+24+8*i) for i in range(11)]; ab=[base+v if v else 0 for v in sec]
            def prop(pr,prefix=''):
                name=prefix+m._asciiz(data,ab[7]+m._u64(data,pr+16)); kind=data[pr+45]
                mi,mc=m._u64(data,pr+32),m._u16(data,pr+40)
                yield name,kind,mi,mc,pr
            for ni in range(n):
                r=ab[0]+40*ni; pc=m._u16(data,r+2); pi=m._u64(data,r+32)
                name=m._utf16z(data,ab[8]+m._u64(data,r+16)*2); out={}
                def walk(idx,cnt,prefix,depth=0):
                    for k in range(cnt):
                        pr=ab[1]+72*(idx+k); pn=prefix+m._asciiz(data,ab[7]+m._u64(data,pr+16)); kind=data[pr+45]
                        mi,mc=m._u64(data,pr+32),m._u16(data,pr+40)
                        if kind in (0,0x13,0x16) or kind>0x20:
                            if depth<4 and mc<64: 
                                out[pn]=('group%x'%kind,mc); 
                                try: walk(mi,mc,pn+'.',depth+1)
                                except Exception: out[pn+'.!']='bad'
                            continue
                        keys=[]
                        for q in range(mc):
                            kr=ab[2]+32*(mi+q); keys.append((round(m._f32(data,kr),3),val(kind,m._u64(data,kr+16))))
                        out[pn]=keys
                walk(pi,pc,'')
                yield mid,name,out
