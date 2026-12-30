"""PEL v15 rows: u8 len, path, u16 1, payload(pos3+w, rot3+w, scale3+w, u16 uid, ...)."""
import struct,re,sys
def rows(b):
    ms=[m.start() for m in re.finditer(rb'[\x08-\x40]effect\\',b) if b[m.start()+1+b[m.start()]:m.start()+3+b[m.start()]]==b'\x01\0']
    for k,s in enumerate(ms):
        n=b[s]; p=s+3+n; e=ms[k+1] if k+1<len(ms) else len(b)
        yield b[s+1:s+1+n].decode().split('\\')[-1],struct.unpack_from('<12f',b,p),struct.unpack_from('<2H',b,p+48),p,e-s,b[p+52:e]
if __name__=='__main__':
    for f in sys.argv[1:]:
        b=open(f,'rb').read(); print(f,b[:16].hex(' ',4))
        for n,v,u,p,l,t in rows(b): print('%-10s uid=%-5d pos=(%.0f %.0f %.0f) rot=(%.0f %.0f %.0f) sc=(%.2f %.2f %.2f) len=%d joint/fl=%s'%(n,u[0],*v[:3],*v[4:7],*v[8:11],l,t[:24].hex(' ',4)))
