/* Shared offsets of the hunter, the drawing calls of the host, and the hook on the
 * standing tick (vt+0x318): while the driver takes a roll, a silkbind or a wiredash
 * out of it, GU's own tick is left out for that frame. */
enum {
    BR_VT=0x1749a88, BR_GROUP1_SLOT=0x318, BR_GROUP1_ORIG=0x2cbfcc,
    BR_DRAWN=0x2749, BR_GROUP=0x2506, BR_ACTION=0x250a, BR_MOTION=0x4b4,
    BR_CLOCK=0x500, BR_BANK_RES=0xf18, BR_BANK=0x64,
    BR_POS_X=0x40, BR_POS_Y=0x44, BR_POS_Z=0x48
};
typedef struct { float x,y; } BrVec2;
typedef struct { Word id,flags; BrVec2 pos,size; } BrViewport;
extern const BrViewport *igGetMainViewport(void);
extern void *igGetFont(void);
extern void *igGetForegroundDrawList_Nil(void);
extern void ImDrawList_AddRectFilled(void *,BrVec2,BrVec2,Word,float,Word);
extern void ImDrawList_AddText_FontPtr(void *,void *,float,BrVec2,Word,const char *,const char *,float,const void *);
static Patch br_patch;
static Call br_native_group1;

static Word br_group1(Word a,Word b,Word c,Word d){
    if(a&&base&&a==local_actor()&&U(a,0)==base+BR_VT&&(dr_roll(a)||dr_wire_idle(a)||dw_idle(a)))return 0;
    return br_native_group1?br_native_group1(a,b,c,d):0;
}
static void br_install(void){
    if(br_patch.address||!base)return;
    Word vt=base+BR_VT;
    static bool tried;
    if(tried)return;
    tried=true;
    if(!slot_take(&br_patch,vt+BR_GROUP1_SLOT,BR_GROUP1_ORIG,(void*)br_group1,&br_native_group1,"standing"))return;
    forge_log(1,"[greatsword] standing hook ready vt=%x group1=%x",base+BR_VT,(Word)(uintptr_t)br_native_group1);
}

static char *br_put(char *p,const char *s){
    while(*s)*p++=*s++;
    return p;
}
static char *br_num(char *p,unsigned v){
    char t[12];
    unsigned n=0;
    if(!v){*p++='0';return p;}
    while(v){t[n++]=(char)('0'+v%10);v/=10;}
    while(n)*p++=t[--n];
    return p;
}
