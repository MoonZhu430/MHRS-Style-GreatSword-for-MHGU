/* R8 feel: sounds, slash arcs, dust, camera shake and rumble of the moves that
 * driver.inc runs.
 *
 * Motions that play under a GU number bring GU's own sounds and effects along;
 * the cue sound table is used only for the Rise motions without one. Every cue
 * fires when the motion clock passes its frame, so hit stop delays it and a
 * cut-off move drops the rest.
 *
 * Call shapes: sounds rise_hammer/sound.inc (emit, audio_ready); effects
 * std_effects.inc:153 (std_full_edge) and std_core_bank.inc:67; rumble
 * rise_pad.inc (rise_pad_play); voice std_hunter_voice.inc (rise_hunter_voice).
 * The shake is GU's own call from its attack handlers (e.g. 0x1163274). */
#include "sound_table.inc"
#include "pad_waves.inc"
enum {
    FE_SOUND_MGR=0x1896f5c, FE_PLAY=0x4ee980, FE_VOICE=0x4eea18, FE_REQUESTS=0x1794210,
    FE_SHAKE=0x2a063c, FE_SPAWN=0x2ae620, FE_REQ_INIT=0x40b10, FE_REQ_FREE=0x40b50,
    FE_MGR=0x18509e8, FE_MGR2=0x188a0d4, FE_LIVE=0x1850a50, FE_LIVE_MAX=112,
    FE_GAP=12                   /* own value: ticks between two shakes */
};
/* SHAKE/LAND: value 0 = by charge level. ARC and DUST: effect number in GU's
 * pl/w00_000. LAND = shake + rumble. */
enum { FK_ARC, FK_DUST, FK_LAND, FK_TRUE, FK_TACKLE, FK_VOICE };
static const struct { uint16_t mot,frame; uint8_t kind,value; } fe_cues[]={
    /* GU draws no arc for these three clips itself */
    {102,35,FK_ARC,2},{102,42,FK_DUST,103},{102,42,FK_LAND,0},
    {105,45,FK_ARC,3},{105,50,FK_DUST,111},{105,50,FK_LAND,0},
    {107,49,FK_ARC,4},{107,50,FK_LAND,0},
    {109,108,FK_LAND,0},
    {117,35,FK_VOICE,2},{117,36,FK_ARC,3},{117,44,FK_LAND,15},
    {117,92,FK_VOICE,3},{117,100,FK_ARC,2},{117,104,FK_DUST,111},{117,104,FK_TRUE,0},
    {121,14,FK_VOICE,1},{121,20,FK_TACKLE,0},
    {122,44,FK_VOICE,2},{122,50,FK_ARC,4},{122,57,FK_DUST,103},{122,64,FK_LAND,0},
    /* R9. Arc frames: tools/r9/arcframe.py; the rest sits on the hit. */
    {162,20,FK_VOICE,1},{190,1,FK_TACKLE,0},{191,14,FK_VOICE,1},{147,22,FK_VOICE,1},{148,22,FK_VOICE,1},{149,22,FK_VOICE,1},{150,22,FK_VOICE,1},
    {146,79,FK_VOICE,1},{146,82,FK_TACKLE,0},
    {161,44,FK_VOICE,3},{161,49,FK_ARC,2},{161,55,FK_DUST,111},{161,55,FK_TRUE,0},
    {195,52,FK_ARC,3},{195,59,FK_DUST,103},{195,59,FK_LAND,15},
    {366,46,FK_ARC,3},{366,52,FK_DUST,103},{366,52,FK_LAND,15},
    {196,33,FK_ARC,3},{196,40,FK_DUST,103},{196,40,FK_LAND,15},
    {360,48,FK_ARC,3},{360,52,FK_DUST,103},{360,52,FK_LAND,15},
    {197,68,FK_VOICE,2},{197,69,FK_ARC,3},{197,75,FK_DUST,111},{197,75,FK_LAND,18},
    {198,30,FK_ARC,0},{199,52,FK_ARC,0},
    {200,23,FK_ARC,0},{200,54,FK_ARC,0},{200,56,FK_VOICE,2},
    {381,46,FK_ARC,0},{363,29,FK_ARC,0},
    {201,67,FK_ARC,1},{202,48,FK_ARC,1},{203,84,FK_VOICE,2},{203,89,FK_ARC,1},{203,92,FK_LAND,15},
    /* R11 in the air; arc frames from tools/r9/arcframe.py */
    {151,60,FK_VOICE,2},{152,16,FK_ARC,1},{152,49,FK_ARC,3},
    {183,10,FK_VOICE,2},{183,14,FK_ARC,3},{174,4,FK_VOICE,1},{164,20,FK_VOICE,1},
    {166,1,FK_DUST,103},{166,1,FK_LAND,15},
    {137,16,FK_ARC,3}                           /* R12.1, slash out of a wiredash */
};
static struct { unsigned mot; float prev; bool native,landing; } fe;
static struct { Word actor,bank,archive,requests; bool told; } fe_audio;
static unsigned fe_logs,fe_rest;

/* Second word of every native routine used here; a routine another plugin has
 * hooked starts with a jump. Checked once, any surprise turns all of it off. */
static bool fe_sites(void){
    static const Word site[][2]={
        {FE_PLAY,0xe3520000},{FE_VOICE,0xe3520000},{FE_SHAKE,0xe24dd008},{FE_SPAWN,0xe24dd008},
        {FE_REQ_INIT,0xe1a04000},{FE_REQ_FREE,0xe1a04000},{0xbac628,0xe1a06000},{0xbac764,0x1a000001}
    };
    static unsigned state;
    if(state)return state==1;
    state=1;
    for(unsigned i=0;i<sizeof site/sizeof *site;i++)
        if(U(base+site[i][0],4)!=site[i][1]&&U(base+site[i][0],0)!=0xe51ff004){
            state=2;
            forge_log(2,"[feel] site mismatch %x got=%x, sounds and effects off",site[i][0],U(base+site[i][0],4));
        }
    return state==1;
}

static bool fe_path(Word p,const char *path){
    for(unsigned i=0;;i++){
        char c=(char)B(p,i);
        if((c=='\\'?'/':c)!=path[i])return false;
        if(!c)return true;
    }
}
static bool fe_audio_ready(Word a){
    Word bank=U(a,BR_BANK_RES);
    if(fe_audio.actor!=a||fe_audio.bank!=bank){
        fe_audio.actor=a;fe_audio.bank=bank;fe_audio.archive=fe_audio.requests=0;fe_audio.told=false;
    }
    if(fe_audio.requests)return true;
    if(!fe_audio.archive){
        if(fe_audio.told)return false;
        Word m=U(base,0x2126a64);
        if(!m)return false;
        typedef Word (*Load)(Word,Word,const char*,Word);
        fe_audio.archive=((Load)(uintptr_t)U(U(m,0),0x30))(m,base+0x2124df0,"arc/forge/rise_gs_audio",1);
        if(!fe_audio.archive&&!fe_audio.told){fe_audio.told=true;forge_log(2,"[feel] sound file not found");}
    }
    if(!fe_audio.archive||(B(fe_audio.archive,0x50)&0x51)!=1)return false;
    Word objects=U(fe_audio.archive,0x64);
    for(unsigned i=0;objects&&i<U(fe_audio.archive,0x68);i++){
        Word p=U(objects,4*i);
        if(p&&U(p,0)==base+FE_REQUESTS&&(B(p,0x50)&0x51)==1&&fe_path(p+8,"sound/se/forge/rise_gs/snd_gs")&&U(p,0x68)==GS_SOUNDS){
            fe_audio.requests=p;
            forge_log(1,"[feel] sounds ready count=%u",GS_SOUNDS);
            return true;
        }
    }
    return false;
}
static unsigned fe_pick(unsigned n){
    static Word seed=0x2b5aee8d;
    if(n<2)return 0;
    seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;
    return seed%n;
}
static void fe_sound(Word a,unsigned number){
    Word manager=U(base,FE_SOUND_MGR);
    if(!manager||number>=GS_SOUNDS||!fe_audio_ready(a))return;
    typedef void (*Play)(Word,unsigned,Word,unsigned,Word,Word,Word);
    ((Play)(uintptr_t)(base+FE_PLAY))(manager,B(a,0x111a)?13:12,fe_audio.requests,number,a,a+BR_POS_X,a);
}
static void fe_voice(Word a,unsigned id){
    Word bank=U(a,0x1290),manager=U(base,FE_SOUND_MGR);
    if(!manager||!bank||U(bank,0)!=base+FE_REQUESTS||(B(bank,0x50)&0x51)!=1)return;
    typedef void (*Voice)(Word,unsigned,Word,unsigned,Word,Word,int);
    ((Voice)(uintptr_t)(base+FE_VOICE))(manager,B(a,0x111a)?13:12,bank,id,a,a,-1);
}
static bool fe_effect(Word a,unsigned uid){
    Word m=U(base,FE_MGR),h=U(a,0x3304);
    if(!m||!h||m!=U(base,FE_MGR2)||U(m,0)!=base+0x1731534||U(a,0xfd4)!=a||U(base,FE_LIVE)>=FE_LIVE_MAX)return false;
    Word table=U(m,0x60),handles=U(m,0x64),refs=U(m,0x68),i=U(h,4);
    if(i>=U(m,0x5c)||!table||!handles||!refs||h!=handles+8*i||!U(refs,4*i))return false;
    Word pel=U(table,4*i);
    if(!pel||!fe_path(pel+8,"effect/pel/pl/w00_000"))return false;
    unsigned char request[0x110] __attribute__((aligned(16)));
    Word r=(Word)(uintptr_t)request;
    call(FE_REQ_INIT,r,0,0,0);
    U(r,0x1c)=2;U(r,0xd0)=a+0xfd0;
    Word made=call(FE_SPAWN,a,1,uid,r);
    call(FE_REQ_FREE,r,0,0,0);
    return made!=0;
}
static void fe_shake(Word a,unsigned id){
    if(fe_rest)return;
    fe_rest=FE_GAP;
    call(FE_SHAKE,a,id,0,0);
}
static void fe_pad(Word a,const uint32_t *wave,float gain){
    Word sound=U(base,FE_SOUND_MGR),address=U(base,0x183cbfc);
    if(!sound||!B(sound,0x1c20)||!address||!U(address,0)||(int16_t)H(a,0x13d6)<=0)return;
    float g[2]={gain,gain};
    call(0xbac628,U(address,0),0,(Word)(uintptr_t)wave,(Word)(uintptr_t)g);
    call(0xbac764,U(address,0),0,0,0);
}
static unsigned fe_level_shake(unsigned level){
    static const uint8_t id[4]={15,15,18,19};
    return id[level&3];
}

/* native: the motion runs under a GU number, GU plays its sounds */
static void fe_preload(Word a){
    if(a&&U(a,0)==base+BR_VT&&U(a,BR_BANK_RES)&&rise_owns_greatsword()&&fe_sites())fe_audio_ready(a);
}
static void fe_begin(unsigned mot,unsigned start,bool native){
    fe.mot=mot;fe.prev=(float)start-.01f;fe.native=native;
    fe.landing=mot==117&&start>=104;     /* the Hunting Edge comes down, not the true charge */
}
static void fe_end(void){fe.mot=0;}

static void fe_tick(Word a,float f,unsigned level){
    if(!fe.mot||!fe_sites())return;
    if(fe_rest)fe_rest--;
    if(f+.25f<fe.prev)fe.prev=-1.f;             /* the hold loops start over */
    float from=fe.prev;
    if(f<=from)return;
    fe.prev=f;
    if(!fe.native)for(unsigned i=0;i<sizeof gs_cues/sizeof *gs_cues;i++)
        if(gs_cues[i].mot==fe.mot&&(float)gs_cues[i].frame>from&&(float)gs_cues[i].frame<=f)
            fe_sound(a,gs_cues[i].first+fe_pick(gs_cues[i].count));
    for(unsigned i=0;i<sizeof fe_cues/sizeof *fe_cues;i++){
        float at=(float)fe_cues[i].frame;
        if(fe_cues[i].mot!=fe.mot||at<=from||at>f)continue;
        unsigned v=fe_cues[i].value,ok=1;
        switch(fe.landing&&fe_cues[i].kind==FK_TRUE?FK_LAND:fe_cues[i].kind){
            case FK_ARC:case FK_DUST:ok=fe_effect(a,v);break;
            case FK_LAND:fe_shake(a,v?v:fe_level_shake(level));fe_pad(a,rumble_ls_7,level>1?1.f:.7f);break;
            case FK_TRUE:fe_rest=0;fe_shake(a,level>2?20:19);fe_pad(a,rumble_ls_18,1.f);break;
            case FK_TACKLE:fe_shake(a,15);fe_pad(a,rumble_ls_14,.7f);break;
            default:fe_voice(a,v);break;
        }
        if(fe_logs<200){
            fe_logs++;
            forge_log(1,"[feel] mot=%u f=%u kind=%u value=%u ok=%u sound=%u",fe.mot,(unsigned)f,fe_cues[i].kind,v,ok,fe_audio.requests!=0);
        }
    }
}
