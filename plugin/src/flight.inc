/* R11 flight. Included by driver.inc.
 *
 * Flight as in the references (rise_hammer/wire.inc impulse, ground_reset,
 * hammer_floor; shared-items/hopper.inc): physics mode 2 with our own velocity
 * and gravity, landed when the feet reach the floor on the way down. GU's floor
 * routine starts its own long drop 350 units up while the jump flag is set, so
 * the flag is hidden from it. Rise's PlayerFsm2AccelSet is metres per frame:
 * times 100. Nothing here knows the great sword, so the
 * wirebug mod can take this file as it is (af_log apart). */
enum {
    AF_VELOCITY=0x1010, AF_GRAVITY=0x1024, AF_FLOOR=0x10f0, AF_JUMP=0x2ed3,
    AF_FLOOR_FN=0x2e846c, AF_LEDGE_SLOT=0x33c, AF_LEDGE_ORIG=0x2c8110,
    AF_MAX=600                  /* own value: frames in the air before GU takes over */
};
static struct { bool on; Word actor; uint8_t jump; float gravity,applied,age; } fly;
static Call af_floor_orig;
static unsigned af_logs;

static bool af_flying(Word a){return fly.on&&a==fly.actor;}
/* on the ground, or in a flight of ours */
static bool dr_level(Word a){return !B(a,DR_AIR)||(af_flying(a)&&B(a,DR_AIR)==2);}
static bool af_ground(Word a){
    return B(a,DR_AIR)!=2||(F(a,BR_POS_X+4)<=F(a,AF_FLOOR)+1.f&&F(a,AF_VELOCITY+4)<=0.f);
}
static void af_log(Word a,const char *what){
    if(af_logs>=300)return;
    af_logs++;
    forge_log(1,"[air] %s state=%u f=%u age=%u y=%d floor=%d v100=%d,%d,%d g100=%d mode=%u",what,dr.state,
        (unsigned)F(a,BR_CLOCK),(unsigned)fly.age,(int)F(a,BR_POS_X+4),(int)F(a,AF_FLOOR),(int)(F(a,AF_VELOCITY)*100.f),
        (int)(F(a,AF_VELOCITY+4)*100.f),(int)(F(a,AF_VELOCITY+8)*100.f),(int)(F(a,AF_GRAVITY)*100.f),B(a,DR_AIR));
}
/* take the body over; its present velocity stays */
static void af_begin(Word a){
    if(!af_flying(a)){
        fly.on=true;fly.actor=a;fly.age=0.f;
        fly.jump=B(a,DR_AIR)?0:B(a,AF_JUMP);
        fly.applied=F(a,AF_GRAVITY);
        /* out of a jump of GU's: its gravity must not outlast the landing (0x2a0024 clears it) */
        fly.gravity=B(a,DR_AIR)?0.f:fly.applied;
    }
    B(a,DR_AIR)=2;B(a,AF_JUMP)=1;
}
static void af_impulse(Word a,uint16_t yaw,float up,float forward,float gravity){
    af_begin(a);
    float turn=(float)yaw/65536.f;
    F(a,AF_VELOCITY)=wb_sine(turn)*forward;
    F(a,AF_VELOCITY+4)=up;
    F(a,AF_VELOCITY+8)=wb_sine(turn+.25f)*forward;
    fly.applied=F(a,AF_GRAVITY)=gravity;
    af_log(a,"impulse");
}
/* land: the feet are on the floor. drop: we let go in mid-air by our own request,
 * GU's floor check then starts its fall. Otherwise GU has taken the hunter (hit). */
static void af_end(Word a,bool land,bool drop){
    if(!fly.on)return;
    fly.on=false;
    if(!a||a!=fly.actor)return;
    if(F(a,AF_GRAVITY)==fly.applied)F(a,AF_GRAVITY)=fly.gravity;
    if(!land&&B(a,DR_AIR)!=2)return;
    B(a,AF_JUMP)=fly.jump;
    if(land||drop){
        B(a,DR_AIR)=0;
        for(unsigned i=0;i<3;i++)F(a,AF_VELOCITY+4*i)=0.f;
    }
}
static Word af_floor(Word a,Word b,Word c,Word d){
    bool hide=a&&af_flying(a)&&B(a,DR_AIR)==2;
    uint8_t old=hide?B(a,AF_JUMP):0;
    if(hide)B(a,AF_JUMP)=0;
    Word res=af_floor_orig(a,b,c,d);
    if(hide&&af_flying(a)&&B(a,DR_AIR)==2)B(a,AF_JUMP)=old;
    return res;
}
