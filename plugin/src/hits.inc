/* R7 damage: Rise's hit timing and numbers in GU's own hit record.
 *
 * Method of the hammer (refs/.../rise_hammer/hammer.c:391-431): 0x2b7240(a,
 * work,row,flags) registers a hit from GU's attack table with a new hit id,
 * then the Rise values replace the row's in the record at a+0x3020 (field
 * order: 0x168960). GU does the rest: contact, sharpness, element, hit stop,
 * bounce. Frames are motion frames, as in the hammer. */
typedef struct {
    uint16_t start,len,renew[2],row,mult,power,ko,exhaust,stop,element,part;
} GsHit;
enum { GH_CUT, GH_COEF, GH_STAMPED, GH_BLUNT };
#include "hits_table.inc"
enum {
    GH_REGISTER=0x2b7240,
    /* cut and impact multiplier in percent, bytes 0x2b70/0x2b71; 255 = weapon
     * default. Native charge levels use 100/110/120/130 (0x162b890), equal to
     * Rise's _MeatCoef 1.1/1.2/1.3. Native blunt moves use 0,100 (0x116217c). */
    GH_MULT=0x29b12c,
    GH_LIVE=0x3025, GH_FLAGS=0x3050, GH_ID=0x3054, GH_POWER=0x3058, GH_KO=0x3076,
    GH_EXHAUST=0x3079, GH_DELAY=0x307c, GH_LEFT=0x3080, GH_STOP=0x308c, GH_SHAPE=0x30a8,
    GH_ELEMENT=0x30b4, GH_PART=0x30b8, GH_CONTACT=0x30d4, GH_TARGET=0x30cc, GH_TARGET2=0x30d0,
    GH_SHAPE_RES=0x319c
};
static struct {
    bool own,landed,told;
    unsigned id,next,seg;
} gh;
static unsigned gh_logs,gh_boost=100,gh_boost_element=100;     /* percent of the power, rage slash */

/* The body capsule is in our own w00.arc; do not index past a foreign table. */
static bool gh_has_body(Word a){
    Word res=U(a,GH_SHAPE_RES),d=res?U(res,0x64):0;
    return d&&U(d,0)==0x535448&&U(d,8)==GH_SHAPES&&U(d,16+8*GH_BODY)==1&&
        U(d,20+8*GH_BODY)==GH_BODY_AT&&H(d,GH_BODY_AT)==255;
}

/* wider blade capsule of the true charge's first hit and the big stamp */
static bool gh_has_wide(Word a){
    if(!gh_has_body(a))return false;
    Word d=U(U(a,GH_SHAPE_RES),0x64);
    return U(d,16+8*GH_WIDE_SHAPE)==3&&U(d,20+8*GH_WIDE_SHAPE)==GH_WIDE_AT;
}

/* A swing that goes on through a change of motion (Rise's workId with a later
 * PlayerHitDeleteAction2): -1 = not, else the frames it has left, 0 = as it is.
 * 0x100 in the flags would end it with the motion (hopper: air.inc:196). */
static int gh_carry=-1;
static bool gh_keep(Word a){
    if(gh_carry<0||!gh.own||H(a,GH_ID)!=gh.id||!B(a,GH_LIVE))return false;
    U(a,GH_FLAGS)&=~0x100u;
    if(gh_carry)F(a,GH_LEFT)=(float)gh_carry;
    gh.next=2;gh.seg=0;
    return true;
}

/* The move is over: switch off a hit that is still ours. */
static void gh_end(Word a){
    if(gh.own&&a){
        if(H(a,GH_ID)==gh.id)B(a,GH_LIVE)=0;
        call(GH_MULT,a,255,255,0);
    }
    gh.own=gh.landed=false;gh.next=gh.seg=0;
}

static void gh_watch(Word a){
    if(!gh.own||gh.landed||H(a,GH_ID)!=gh.id||B(a,GH_CONTACT)!=1||!U(a,GH_TARGET)||!U(a,GH_TARGET2))return;
    gh.landed=true;
    if(gh_logs<400){gh_logs++;forge_log(1,"[gs] contact id=%u mv=%u",gh.id,H(a,GH_POWER));}
}

/* first/second: table entries of the move, GH_COUNT = none */
static void gh_run(Word a,unsigned first,unsigned second,unsigned level,float f){
    gh_watch(a);
    unsigned which=gh.next?second:first;
    if(gh.next>1||which>=GH_COUNT)return;
    if(level>3)level=3;
    const GsHit *h=&gh_table[which][level];
    /* a renewal gives the same swing a new hit id: it can hit again */
    unsigned from=h->start,len=h->len;
    for(unsigned i=0;i<gh.seg;i++)from+=h->renew[i];
    bool more=gh.seg<2&&h->renew[gh.seg];
    if(more)len=h->renew[gh.seg];
    if(f<(float)from)return;
    if(more)gh.seg++;else{gh.next++;gh.seg=0;}
    float left=(float)(from+len)-f;
    if(left<=0.f)return;
    if(first==GH_TACKLE&&!gh_has_body(a)){
        if(!gh.told)forge_log(2,"[gs] no body shape, tackle has no hit");
        gh.told=true;
        return;
    }
    call(GH_REGISTER,a,0,h->row,0);
    gh.own=true;gh.landed=false;gh.id=H(a,GH_ID);
    call(GH_MULT,a,h->mult==GH_BLUNT?0:h->mult==GH_STAMPED?110:h->mult==GH_COEF?100+10*level:255,
        h->mult==GH_BLUNT?100:255,0);
    U(a,GH_SHAPE)=first==GH_TACKLE?GH_BODY:gh_wide[which][level]&&gh_has_wide(a)?GH_WIDE_SHAPE:0;
    unsigned power=h->power*gh_boost/100;
    H(a,GH_POWER)=(uint16_t)power;
    B(a,GH_KO)=(uint8_t)h->ko;
    B(a,GH_EXHAUST)=(uint8_t)h->exhaust;
    B(a,GH_STOP)=h->stop>1?(uint8_t)h->stop:0;
    F(a,GH_ELEMENT)*=.0001f*(float)(h->element*gh_boost_element);
    F(a,GH_PART)*=.01f*(float)h->part;
    F(a,GH_DELAY)=0.f;
    /* the record ages once on the tick it is registered (0x169220) */
    float tick=F(a,0x1c);
    F(a,GH_LEFT)=left+(tick>0.f&&tick<=6.f?tick:0.f);
    B(a,GH_LIVE)=1;
    if(gh_logs<400){
        gh_logs++;
        forge_log(1,"[gs] hit move=%u level=%u mv=%u ko=%u id=%u f=%u left=%u",which,level,power,h->ko,gh.id,(unsigned)f,(unsigned)left);
    }
}
