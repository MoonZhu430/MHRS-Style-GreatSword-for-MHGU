"""PSL v2 (effect\\psl\\...): effects by motion slot. File: 'PSL\\0', u16 2, u16 count,
u32 clip[count]; clip = u32 frames, u16 ?, u8 0x20, u8 flags, u32 data, u32 0;
data(0x14c) = u32 used, u16 uid[32], u32 group[32], u32 unk[32], u32 nseg, u32 seg;
seg = u32 on-bits, u32 frames."""
import struct
def clips(b):
    n=struct.unpack_from('<H',b,6)[0]
    for i,o in enumerate(struct.unpack_from('<%dI'%n,b,8)):
        if not o: continue
        fr,u4,k,fl,dp,z=struct.unpack_from('<IHBBII',b,o)
        used=struct.unpack_from('<I',b,dp)[0]; uid=struct.unpack_from('<32H',b,dp+4)
        g=struct.unpack_from('<32I',b,dp+0x44); u=struct.unpack_from('<32I',b,dp+0xc4); ns,sp=struct.unpack_from('<2I',b,dp+0x144)
        segs=[struct.unpack_from('<2I',b,sp+8*k) for k in range(ns)]
        yield i,dict(frames=fr,u4=u4,k=k,fl=fl,used=used,uid=uid,group=g,unk=u,segs=segs,z=z,off=o)
def on(c):
    out=[]
    for ch in range(32):
        if not c['used']>>ch&1: continue
        t=0;rs=[]
        for s,f in c['segs']:
            if s>>ch&1:
                if rs and rs[-1][1]==t: rs[-1][1]=t+f
                else: rs.append([t,t+f])
            t+=f
        out.append((ch,c['uid'][ch],c['group'][ch],c['unk'][ch],rs))
    return out
if __name__=='__main__':
    import sys
    for i,c in clips(open(sys.argv[1],'rb').read()): print(i,c['frames'],c['u4'],c['k'],c['fl'],on(c))
