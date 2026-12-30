"""Root travel per frame: GU front roll (com 28) vs Rise mot 10; walk loop fields."""
import struct,math
from gufk import *
from pathlib import Path
co=(R/'build/R8/raw/co_0.lmt').read_bytes(); our=lmt(OURS); nat=lmt(NATIVE)
def hdr(d,i): o=struct.unpack_from('<I',d,8+4*i)[0]; return [hex(x) for x in struct.unpack_from('<16I',d,o)]
print('co28',hdr(co,28)); print('our275',hdr(our,275)); print('gu4',hdr(nat,4)); print('our22',hdr(our,22)); print('our11',hdr(our,11))
a,b=Clip(co,28),Clip(our,275)
for n,c in (('gu',a),('rise',b)):
    k=c.t.get((255,4)) or c.t.get((0,1)); print(n,c.frames,[(f,round(at(k,f,0)[2])) for f in range(0,c.frames,6)])
    print('  hip y',[(f,round(c.joint(0,f)[0][1])) for f in range(0,c.frames,6)])
