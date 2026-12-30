"""Rise great sword sounds -> private GU request bank and cue table.

Method: refs/MHGU-Rise-Style-Hammer rise_hammer/sound.py and
rathian_ride/tools/stage_rise_audio.py (container layouts). Cues are the
motion's own SoundTrigger keys. Hunter voice, footsteps and ground-material
cues are left out: their events live in other banks and depend on switches.
"""
import re, struct, subprocess, sys, wave, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; sys.path[:0]=[str(Path(__file__).parent),str(ROOT/'refs/MHGU-Rise-Style-Hammer/06_tools')]
import tracks
from bank import W, EV, media, wel
from arc_tool import read_entries, unpack_one
WORK=ROOT/'build/R8/audio'; WORK.mkdir(parents=True,exist_ok=True)
VGM=ROOT/'tools_ext/vgmstream/vgmstream-cli.exe'; VGA=ROOT/'tools_ext/vgaudio/VGAudioCli.exe'
WAVE,BANK,REQ=0x79C47B59,0x15D782FB,0x1BCC4966
RES=r'sound\se\forge\rise_gs\snd_gs'
ARC=ROOT/'build/RiseGreatSword/romfs/nativeNX/arc/forge/rise_gs_audio.arc'
GU=Path('H:/Windows-MHGUXX-Relink/data/romfs/nativeNX/arc/weapon/w07/snd/mat.arc')
RATE=48000
# loudest 80 ms and peak in dBFS after the request gain, by role; same scale
# as the hammer's LEVELS table so both mods sit alike in GU's mix
SWING,HEAVY,ACCENT,CHARGE,HANDLE=(-16.,-6.),(-17.,-7.),(-19.,-8.),(-21.,-9.),(-25.,-11.)
LEVEL={995766203:SWING,1402691754:HEAVY,1746248958:ACCENT,2277576610:ACCENT,3906225301:HEAVY,146661897:ACCENT,
       3674937499:HEAVY,3556184411:(-27.,-12.),2226779168:CHARGE,2553188501:CHARGE,114576062:(-24.,-10.),
       # R9 switch skills; class by where the cue sits: just before the hit, or in a grip change
       988392532:SWING,2221780062:SWING,2395994564:SWING,3855731475:HANDLE,158988649:ACCENT,
       # R12.1 silk: thread thrown, thread pulls (pl_wire_action)
       1054982560:ACCENT,3980404286:ACCENT,3869429809:HANDLE,2008494067:HANDLE,3607295004:HANDLE,   # the last three: hanging on it
       608102522:HANDLE,1044221162:HANDLE,2080557530:HANDLE,2153648460:HANDLE,3408560971:HANDLE,3644072449:HANDLE,1710458914:HANDLE}
def graph(n):
    r=ET.parse(ROOT/f'build/R8/xml/{n}.xml')
    assert next(r.iter('error'),None) is None
    return {int(f.get('value')):o for o in r.iter('object') for f in o.findall('field') if f.get('name')=='ulID'}
def fields(o,n): return [int(f.get('value')) for f in o.iter('field') if f.get('name')==n]
def leaves(db,i):
    o=db[i]; k=o.get('name')
    if k=='CAkSound': return [i]
    if k=='CAkSwitchCntr':      # weapon specific branch: the plain blade (oneoff_110), as in the references
        assert fields(o,'ulGroupID')==[1356166406]
        n=next(fields(p,'NodeID') for p in o.iter('object') if p.get('name')=='CAkSwitchPackage' and fields(p,'ulSwitchID')==[2016381608])
    else: n=fields(o,{'CAkEvent':'ulActionID','CAkActionPlay':'idExt','CAkRanSeqCntr':'ulChildID'}[k])
    return [x for j in n for x in leaves(db,j)]
def pitch(db,i):
    c=0.
    while i:
        o=db[i]
        for b in o.iter('object'):
            if b.get('name')=='AkPropBundle':
                r={f.get('name'):f.get('value') for f in b.findall('field')}
                if r.get('pID')=='2' and 'pValue' in r: c+=float(r['pValue'])
        i,=fields(o,'DirectParentID')
    return round(c)
def templates():
    raw,_,ent=read_entries(str(GU))
    def get(kind,tail=''): return unpack_one(raw,next(e for e in ent if e['hash']==kind and e['name'].endswith(tail)))[0]
    w,b,r=get(WAVE),get(BANK,'snd_wp_swo_com'),get(REQ,'snd_wp_swo_com')
    assert w[:8]==b'\2\0\0\0\1\0\0\1' and struct.unpack_from('<4s4I',b)==(b'SBKR',4,1,8,1) and struct.unpack_from('<4sI',r)==(b'SRQR',5)
    end=b.index(0,32); assert b[32:end].endswith(b'swo_grd_imp')
    v=b[end+5:end+81]; row=r[52+132*3:52+132*4]
    assert v[71:75]==bytes([61,61,61,0]) and row[:4]==bytes([61,0,61,127]) and struct.unpack_from('<I',row,84)[0]==0
    return w[:0x78],v,struct.pack('<f',1.)+b[-4:],row
def encode(job):
    wem,blob,head=job; src,pcm,dsp=(WORK/f'{wem}.{e}' for e in('wem','wav','dsp')); src.write_bytes(blob)
    subprocess.run([str(VGM),'-i','-o',str(pcm),str(src)],check=True,capture_output=True)
    with wave.open(str(pcm),'rb') as f:
        ch,rate,n=f.getnchannels(),f.getframerate(),f.getnframes(); assert f.getsampwidth()==2 and rate==RATE
        x=np.frombuffer(f.readframes(n),'<i2').reshape(-1,ch).astype(float).mean(1)
    with wave.open(str(pcm),'wb') as f: f.setparams((1,2,rate,n,'NONE','')); f.writeframes(np.rint(x).astype('<i2').tobytes())
    subprocess.run([str(VGA),str(pcm),str(dsp)],check=True,capture_output=True)
    d=dsp.read_bytes(); count,nib,dr,loop,fmt=struct.unpack_from('>3I2H',d); assert (count,dr,loop,fmt)==(n,rate,0,0)
    size=(nib+1)//2; h=bytearray(head); struct.pack_into('<If',h,8,size,count/rate); struct.pack_into('<16h',h,0x18,*struct.unpack_from('>16h',d,0x1c))
    struct.pack_into('<6I',h,0x60,count,rate,0,0,count-1,0); body=d[0x60:0x60+size]; assert len(body)==size
    return wem,bytes(h)+body+bytes(-size%256),x/32768
db=lambda v:20*np.log10(max(v,1e-9))
def rms80(x):
    k=RATE*80//1000; e=np.cumsum(np.pad(x*x,(k,k))); return db((np.max(e[k:]-e[:-k])/k)**.5)
def main():
    drv=(ROOT/'plugin/src/driver.inc').read_text(encoding='utf8'); mots={int(m) for m in re.findall(r'\[DS_\w+\]\s*=\{(\d+),DK',drv)}|{700+int(m) for m in re.findall(r'DW_ROW\(DS_\w+,(\d+),',drv)}
    com=dict(wel(EV/'pl_wp_g_swd_com.wel.11')); g=graph('pl_wp_g_swd_com'); assert len(mots)>25
    line=dict(wel(EV.parents[2]/'Pl_Com/EventList/pl_wire_action.wel.11')); gw=graph('pl_wire_action'); assert not set(line)&set(com)
    com|=line; bank=lambda t:gw if t in line else g
    cues=set()
    MOT=Path('G:/natives/STM/player/mot')
    # motions 700 + id are the clips of plc_Wire_004 (tools/r12/build_wire.py); 770.. of plc_Field_000 have no silk
    for mid,name,o in [*tracks.tracks((MOT/'plw_GreatSword_100.motlist.528').read_bytes()),
                       *((700+m,n,o) for m,n,o in tracks.tracks((MOT/'plc_Wire_004.motlist.528').read_bytes()) if m not in(70,71,72,73,74))]:
        if mid not in mots or 'Trigger' not in name or 'Culling' in name: continue
        keys=o.get('_TriggerId',[])
        if name.endswith('SoundLoopTriggerTracks'): keys=keys[::2]   # start/end pairs; the sample itself is a one-shot
        cues|={(mid,int(f),t) for f,t in keys if t in com}
    # 2164919861 has no sample, 4164785099 depends on the armour worn
    cues={c for c in cues if c[2]!=4164785099 and leaves(bank(c[2]),com[c[2]])}
    missing={t for _,_,t in cues}-set(LEVEL); assert not missing,missing
    med={m:b for n in('pl_wp_g_swd_com_media','pl_wp_g_swd_com_khk_media','pl_wp_g_swd_oneoff_110_media','pl_wire_action_media','pl_wire_action_khk_media') for m,b in media(n).items()}
    voices,ids=[],{}
    for t in sorted({t for _,_,t in cues}):
        q=bank(t); l=leaves(q,com[t]); ids[t]=(len(voices),len(l)); voices+=[(t,fields(q[i],'sourceID')[0],pitch(q,i)) for i in l]
    head,voice,tail,rowt=templates(); wems=sorted({w for _,w,_ in voices})
    with ThreadPoolExecutor(4) as p: enc={w:(b,x) for w,b,x in p.map(encode,[(w,med[w],head) for w in wems])}
    res,vb,rows={},[],[]
    for i,(t,w,cents) in enumerate(voices):
        b,x=enc[w]; path=rf'sound\se\forge\rise_gs\wav\w{w}'; res[path,WAVE]=b; key=36+i; assert key<128
        q=bytearray(voice); q[1],q[5]=1,127; struct.pack_into('<3hH',q,12,0,0,0,0); q[71:74]=bytes([key]*3); vb.append(path.encode()+b'\0'+struct.pack('<I',WAVE)+q)
        gain=min(LEVEL[t][0]-rms80(x),LEVEL[t][1]-db(np.abs(x).max()))
        r=bytearray(rowt); struct.pack_into('<HB',r,0,i,key); struct.pack_into('<h',r,14,0x500+i); struct.pack_into('<2f2i',r,36,gain,gain,cents,0); rows.append(r)
        print(i,t,w,'cents',cents,'gain %.1f rms %.1f peak %.1f'%(gain,rms80(x)+gain,db(np.abs(x).max())+gain),'%.2fs'%(len(x)/RATE))
    n=len(rows); res[RES,BANK]=struct.pack('<4s4IHHII',b'SBKR',4,1,n,1,0,0x800+2*n,0,0)+b''.join(vb)+tail
    nm=RES.encode()+b'\0'; d=52+132*n; end=(d+4+len(nm)+15)&~15
    res[RES,REQ]=(struct.pack('<4s7I5I',b'SRQR',5,n,0,0,0,0,0x0291DF77,d,end,end,end,end)+b''.join(rows)+struct.pack('<I',d+4)+nm).ljust(end,b'\0')
    off=12+80*len(res); rec,pay=[],[]
    for (p,k),b in res.items():
        z=zlib.compress(b,9); assert len(p)<64; rec.append(struct.pack('<64s4I',p.encode(),k,len(z),len(b)|0x40000000,off)); pay.append(z); off+=len(z)
    ARC.parent.mkdir(parents=True,exist_ok=True); ARC.write_bytes(struct.pack('<4sHHI',b'ARC\0',17,len(rec),0)+b''.join(rec)+b''.join(pay))
    raw,_,ent=read_entries(str(ARC)); assert {(e['name'],e['hash']):unpack_one(raw,e)[0] for e in ent}=={k:bytes(v) for k,v in res.items()}
    L=['/* generated by tools/r8/gen_audio.py: motion, frame, first request, variants */',f'enum {{ GS_SOUNDS={n} }};','static const struct { uint16_t mot,frame; uint8_t first,count; } gs_cues[]={']
    L+=['{%d,%d,%d,%d},'%(m,f,*ids[t]) for m,f,t in sorted(cues)]+['};','']
    (ROOT/'plugin/src/sound_table.inc').write_text('\n'.join(L)); print(len(cues),'cues',n,'voices',len(wems),'waves',ARC.stat().st_size,'bytes; no cue:',sorted(mots-{m for m,_,_ in cues}))
main()
