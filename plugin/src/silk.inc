/* R10.3 silk: the threads of the silkbinds, the Power Sheathe arm band and the
 * light on the sword in the Adamant stance.
 *
 * All are GU's type-1 polyline effect (tools/r10/gen_silk.py); a hook on its
 * draw routine writes the points each frame. Loading, spawning and drawing as in
 * refs/.../shared-items/wire_line.inc and wire_fx.inc (emit_group2_fx).
 * From Rise: thread ends and frames (PlayerFsm2ActionHunterWireCreate / Detach);
 * the band's joint and ring (epvs-prg_0000_cm element 4050 on R_Arm_02, mesh
 * 0004_cm_10_1306: a ring that waves twice round, 12 % of its radius); that the
 * stance lights the sword itself (great sword element 500: aura_sword,
 * rim_light_skyblue, glow). Radii, widths and strengths are ours: GU cannot play
 * Rise's particles. */
enum {
    SI_DRAW=0xab1bec, SI_HANDLE=0x3268d8, SI_POINTS=13,
    SI_PROOF=0x1731578, SI_EFFECT=0x17317dc, SI_PEL=0x175261c,
    SI_HAND=8, SI_R_ELBOW=11, SI_R_HAND=12,
    SI_VIEW=0x184d750
};
enum {
    SI_THREAD, SI_THREAD_B,
    SI_BAND, SI_RING_B, SI_RING_C, SI_BAND_GLOW,
    SI_BLADE, SI_AURA, SI_EDGE_A, SI_EDGE_B,
    SI_RING, SI_RAY, SI_TRAIL=SI_RAY+6, SI_TRAIL_GLOW, SI_LINES
};
typedef struct { uint16_t mot; uint8_t start,move,end; int16_t from[3],to[3]; } SiCast;
#define SI_LEAP {80,20,20},{0,56,-480}
static const SiCast si_casts[]={
    /* 3839: from the waist (IsCogBase), so 80 higher */
    {151,24,10,74,{0,180,100},{0,480,400}},
    {162,24,4,60,{0,100,100},{0,100,500}},                                      /* 4018 */
    {147,28,4,50,{0,50,200},{0,80,550}},{148,28,4,50,{0,50,200},{0,80,500}},    /* 3861, 3866 */
    {149,28,4,50,{0,50,200},{0,80,500}},{150,28,4,50,{0,50,-200},{0,80,-500}},  /* 3867, 3868 */
    {191,20,4,36,SI_LEAP},{186,20,4,36,SI_LEAP},{187,20,4,36,SI_LEAP},{188,20,4,36,SI_LEAP} /* 4226-4233 */
};
/* the same order as LINES in gen_silk.py: uid 0x3f10 + index */
static const char *const si_paths[SI_LINES]={
    "effect\\rise_gs\\strand_a","effect\\rise_gs\\strand_b",
    "effect\\rise_gs\\band_a","effect\\rise_gs\\band_b","effect\\rise_gs\\band_c","effect\\rise_gs\\band_glow",
    "effect\\rise_gs\\blade","effect\\rise_gs\\blade_aura","effect\\rise_gs\\edge_a","effect\\rise_gs\\edge_b",
    "effect\\rise_gs\\ring","effect\\rise_gs\\ray_a","effect\\rise_gs\\ray_b","effect\\rise_gs\\ray_c",
    "effect\\rise_gs\\ray_d","effect\\rise_gs\\ray_e","effect\\rise_gs\\ray_f",
    "effect\\rise_gs\\trail","effect\\rise_gs\\trail_glow"};
static const uint8_t si_counts[SI_LINES]={9,9,13,13,13,13,5,5,9,9,13,5,5,5,5,5,5,13,13};
static const uint16_t si_life[SI_LINES]={240,240,640,640,640,640,240,240,240,240,240,240,240,240,240,240,240,240,240};
static struct { Word archive,manager,handle,resource[SI_LINES]; bool told; } si;
static struct SiLine { Word actor,proof,effect,manager; float age; bool drawn; } si_lines[SI_LINES];
static float si_end[3];
static float si_past[SI_POINTS][3];        /* where the hunter was, newest first */
enum { SI_BURST=16 };
static unsigned si_hand=SI_HAND;
typedef void (*SiDraw)(Word,Word,Word,Word);
static SiDraw si_draw_orig;
static unsigned si_logs;

static bool si_same(Word p,const char *path){
    for(unsigned i=0;;i++){
        char c=(char)B(p,i);
        if((c=='/'?'\\':c)!=path[i])return false;
        if(!c)return true;
    }
}
static bool si_ready(void){
    if(!si_draw_orig)return false;
    if(!si.archive){
        if(si.told)return false;
        Word m=U(base,0x2126a64);
        if(!m)return false;
        typedef Word (*Load)(Word,Word,const char*,Word);
        si.archive=((Load)(uintptr_t)U(U(m,0),0x30))(m,base+0x2124df0,"arc/forge/rise_gs_line",1);
        if(!si.archive){si.told=true;forge_log(2,"[silk] effect file not found");return false;}
    }
    Word manager=U(base,FE_MGR);
    if((B(si.archive,0x50)&0x51)!=1||!manager||manager!=U(base,FE_MGR2)||U(manager,0)!=base+0x1731534)return false;
    if(si.handle&&si.manager==manager)return true;
    Word objects=U(si.archive,0x64),count=U(si.archive,0x68),pel=0;
    for(unsigned i=0;objects&&i<count;i++){
        Word p=U(objects,4*i);
        if(!p||(B(p,0x50)&0x51)!=1)return false;
        for(unsigned k=0;k<SI_LINES;k++)if(si_same(p+8,si_paths[k]))si.resource[k]=p;
        if(U(p,0)==base+SI_PEL&&si_same(p+8,"effect\\pel\\pl\\rise_gs_line"))pel=p;
    }
    if(!pel)return false;
    for(unsigned k=0;k<SI_LINES;k++)if(!si.resource[k])return false;
    Word handle=call(SI_HANDLE,manager,pel,0,0);
    if(!handle||U(handle,4)>=U(manager,0x5c))return false;
    si.handle=handle;si.manager=manager;
    forge_log(1,"[silk] lines ready");
    return true;
}
static Word si_joint(Word a,unsigned joint){
    Call f=(Call)(uintptr_t)U(U(a,0),0xd0);
    return f?f(a,joint,0,0):0;
}
static Word si_effect(struct SiLine *l,unsigned k){
    if(l->proof&&U(l->proof,0)==base+SI_PROOF){
        Word child=U(l->proof,0x150);
        if(child&&U(child,0)==base+SI_EFFECT&&U(child,0xf4)==si.resource[k]){l->effect=child;l->proof=0;}
    }
    Word e=l->effect;
    return e&&U(e,0)==base+SI_EFFECT&&U(e,0xf4)==si.resource[k]?e:0;
}
static void si_clear(unsigned k,Word a){
    struct SiLine *l=&si_lines[k];
    if(l->actor&&l->actor==a&&l->manager==U(base,FE_MGR)){
        Word e=si_effect(l,k);
        /* uEffect::Finish */
        if(e&&U(U(e,0),0x70)==base+0x9bd2d4)call(0x9bd2d4,e,0,0,0);
    }
    l->actor=l->proof=l->effect=0;
    l->drawn=false;
}
static void si_keep(unsigned k,Word a,float step){
    struct SiLine *l=&si_lines[k];
    if(l->actor==a&&l->manager==si.manager){
        l->age+=step;
        if(l->age<(float)si_life[k]-6.f)return;
    }
    si_clear(k,a);
    unsigned char storage[0x110] __attribute__((aligned(16)));
    Word r=(Word)(uintptr_t)storage;
    call(FE_REQ_INIT,r,0,0,0);
    U(r,8)=2;U(r,20)|=1;
    for(unsigned i=0;i<3;i++)F(r,32+4*i)=F(a,BR_POS_X+4*i);
    U(r,44)=0;
    typedef Word (*Spawn)(Word,Word,Word,Word,Word,Word);
    Word proof=((Spawn)(uintptr_t)U(U(a,0),0x138))(a,si.handle,2,0x3f10+k,r,U(a,0x3310));
    call(FE_REQ_FREE,r,0,0,0);
    if(!proof)return;
    l->actor=a;l->proof=proof;l->manager=si.manager;l->age=0.f;
}

static float si_sine(float turn){           /* turn >= 0, in whole circles */
    return wb_sine(turn-(float)(unsigned)turn);
}
static bool si_unit(float v[3]){
    float square=v[0]*v[0]+v[1]*v[1]+v[2]*v[2],root;
    __asm__("vsqrt.f32 %0, %1":"=t"(root):"t"(square));
    if(!(root>.001f))return false;
    for(unsigned i=0;i<3;i++)v[i]/=root;
    return true;
}
static void si_cross(const float a[3],const float b[3],float out[3]){
    out[0]=a[1]*b[2]-a[2]*b[1];out[1]=a[2]*b[0]-a[0]*b[2];out[2]=a[0]*b[1]-a[1]*b[0];
}
/* two axes square to d; `near` only settles where the first one starts */
static bool si_frame(const float d[3],const float near[3],float u[3],float v[3]){
    si_cross(near,d,u);
    if(!si_unit(u))return false;
    si_cross(d,u,v);
    return true;
}
/* step towards the camera, so that a light on the sword is not inside it
 * (charge_camera_offset in charge_fx.inc) */
static void si_toward_camera(Word a,float distance,float at[3]){
    Word manager=U(base,SI_VIEW),view=manager?U(manager,0x54):0;
    if(!view||U(view,0x85c)!=a)return;
    float pitch=(float)H(view,0x9d8)/65536.f,yaw=(float)H(view,0x9dc)/65536.f,flat=si_sine(pitch+.25f);
    at[0]+=distance*flat*si_sine(yaw);
    at[1]-=distance*si_sine(pitch);
    at[2]+=distance*flat*si_sine(yaw+.25f);
}
static bool si_thread_points(unsigned k,const struct SiLine *l,float out[SI_POINTS][3]){
    Word hand=si_joint(l->actor,si_hand);
    if(!hand)return false;
    static const float up[3]={0.f,1.f,0.f};
    float d[3],dir[3],u[3],v[3],span=0.f;
    unsigned last=si_counts[k]-1u;
    for(unsigned i=0;i<3;i++)dir[i]=d[i]=si_end[i]-F(hand,48+4*i);
    bool waves=last>1&&si_unit(dir)&&si_frame(dir,up,u,v);
    if(waves)for(unsigned i=0;i<3;i++)span+=d[i]*dir[i];
    float amp=span*.04f<12.f?span*.04f:12.f;        /* two crossed strands, write_silk_vertices in wire_line.inc */
    for(unsigned n=0;n<=last;n++){
        float t=(float)n/(float)last,w=4.f*t*(1.f-t)*amp,turn=.5f*t+l->age/21.f+(k==SI_THREAD_B?.5f:0.f);
        float a=waves?w*si_sine(turn):0.f,b=waves?w*si_sine(turn+.25f):0.f;
        for(unsigned i=0;i<3;i++)out[n][i]=F(hand,48+4*i)+d[i]*t+(waves?a*u[i]+b*v[i]:0.f);
    }
    return true;
}
static bool si_band_points(unsigned k,const struct SiLine *l,float out[SI_POINTS][3]){
    /* place on the forearm (0 elbow, 1 hand), radius, tilt, circles per frame */
    static const struct { float along,radius,tilt,speed; } rings[4]={
        {.30f,17.f,.20f,1/80.f},{.55f,20.f,-.38f,1/110.f},{.85f,15.f,.30f,1/65.f},{.55f,17.f,0.f,1/90.f}};
    Word elbow=si_joint(l->actor,SI_R_ELBOW),hand=si_joint(l->actor,SI_R_HAND);
    if(!elbow||!hand)return false;
    float d[3],near[3],u[3],v[3];
    for(unsigned i=0;i<3;i++){d[i]=F(hand,48+4*i)-F(elbow,48+4*i);near[i]=F(elbow,32+4*i);}
    float whole[3]={d[0],d[1],d[2]};
    if(!si_unit(d))return false;
    if(!si_frame(d,near,u,v)){
        for(unsigned i=0;i<3;i++)near[i]=F(elbow,16+4*i);
        if(!si_frame(d,near,u,v))return false;
    }
    unsigned r=k-SI_BAND;
    float spin=l->age*rings[r].speed,radius=rings[r].radius;
    for(unsigned n=0;n<SI_POINTS;n++){
        float at=(float)n/(float)(SI_POINTS-1),c=radius*si_sine(at+.25f),s=radius*si_sine(at),
              lift=radius*(.12f*si_sine(2.f*(at+spin))+rings[r].tilt*si_sine(at+spin));
        for(unsigned i=0;i<3;i++)out[n][i]=F(elbow,48+4*i)+whole[i]*rings[r].along+u[i]*c+v[i]*s+d[i]*lift;
    }
    return true;
}
static bool si_blade_points(unsigned k,const struct SiLine *l,float out[SI_POINTS][3]){
    /* The blade is the model's Z axis, its width X. tools/r10/blades.py over all
     * 134 great swords: guard about 25, tip 199-232 for the middle half. */
    Word a=l->actor,model=U(a,0x23a0);
    if(!model||U(model,0x30)!=a||!(B(a,0x2749)&1))return false;
    unsigned last=si_counts[k]-1u;
    float side=k==SI_EDGE_A?26.f:k==SI_EDGE_B?-26.f:0.f;
    for(unsigned n=0;n<=last;n++){
        float t=(float)n/(float)last,z=20.f+185.f*t;
        /* the rim strands close at the tip and flicker a little */
        float x=side*(t>.8f?(1.f-t)*4.5f+.1f:1.f)+(side!=0.f&&n&&n<last?3.f*si_sine(t*2.f+l->age/17.f+(side<0.f?.5f:0.f)):0.f);
        for(unsigned i=0;i<3;i++)out[n][i]=F(model,0xe0+4*i)+z*F(model,0xd0+4*i)+x*F(model,0xb0+4*i);
        if(k!=SI_AURA)si_toward_camera(a,20.f,out[n]);
    }
    return true;
}
/* The blocked hit: a ring that opens and six rays thrown out, square to the camera
 * on the middle of the sword. Sizes are ours, element 502 is a particle effect. */
static bool si_burst_points(unsigned k,const struct SiLine *l,float out[SI_POINTS][3]){
    static const float up[3]={0.f,1.f,0.f},way[6]={.06f,.19f,.37f,.53f,.71f,.88f},far[6]={1.f,.7f,.9f,1.f,.75f,.85f};
    Word model=U(l->actor,0x23a0),manager=U(base,SI_VIEW),view=manager?U(manager,0x54):0;
    if(!model||U(model,0x30)!=l->actor||!view)return false;
    float d[3],u[3],v[3],at[3],t=F(l->actor,BR_CLOCK)/(float)SI_BURST;
    if(!(t>=0.f&&t<=1.f))return false;
    for(unsigned i=0;i<3;i++){
        d[i]=F(view,0x40+4*i)-F(view,0x60+4*i);
        at[i]=F(model,0xe0+4*i)+95.f*F(model,0xd0+4*i);
    }
    if(!si_unit(d)||!si_frame(d,up,u,v))return false;
    float open=1.f-(1.f-t)*(1.f-t);
    unsigned last=si_counts[k]-1u;
    for(unsigned n=0;n<=last;n++){
        float s=(float)n/(float)last,turn=s,r=25.f+110.f*open;
        if(k!=SI_RING){
            float from=200.f*open*open,to=60.f+180.f*open;      /* the tail catches up */
            turn=way[k-SI_RAY];r=(from+(to-from)*s)*far[k-SI_RAY];
        }
        float a=r*si_sine(turn+.25f),b=r*si_sine(turn);
        for(unsigned i=0;i<3;i++)out[n][i]=at[i]+a*u[i]+b*v[i]+30.f*d[i];
    }
    return true;
}
/* world points of line k; false = not now */
static bool si_points(unsigned k,const struct SiLine *l,float out[SI_POINTS][3]){
    if(k>=SI_TRAIL){
        for(unsigned n=0;n<SI_POINTS;n++)for(unsigned i=0;i<3;i++)out[n][i]=si_past[n][i];
        return true;
    }
    if(k>=SI_RING)return si_burst_points(k,l,out);
    return k<SI_BAND?si_thread_points(k,l,out):k<SI_BLADE?si_band_points(k,l,out):si_blade_points(k,l,out);
}
static void si_draw(Word generator,Word render,Word pass,Word output){
    Word effect=generator?U(generator,8):0,resource=effect?U(effect,0xf4):0;
    for(unsigned k=0;k<SI_LINES;k++){
        if(!resource||resource!=si.resource[k])continue;
        struct SiLine *l=&si_lines[k];
        float at[SI_POINTS][3];
        Word particle=U(generator,0xb0);
        unsigned offset=H(generator,0xd4),count=si_counts[k];
        /* an old instance lives on until GU recycles it: not drawn */
        if(!(l->actor&&l->manager==U(base,FE_MGR)&&si_effect(l,k)==effect&&particle&&
           B(particle,125)==count&&offset>=0x80&&offset<=0x300&&si_points(k,l,at)))return;
        for(unsigned sample=0;sample<2;sample++)for(unsigned n=0;n<count;n++)for(unsigned i=0;i<3;i++)
                F(particle,offset+16*(sample*count+n)+4*i)=at[n][i]-F(particle,0x20+16*sample+4*i);
        if(!l->drawn&&si_logs<60){
            si_logs++;
            forge_log(1,"[silk] line %u drawn at %d,%d,%d actor %d,%d,%d",k,(int)at[0][0],(int)at[0][1],(int)at[0][2],
                (int)F(l->actor,BR_POS_X),(int)F(l->actor,BR_POS_X+4),(int)F(l->actor,BR_POS_X+8));
        }
        l->drawn=true;
        break;
    }
    si_draw_orig(generator,render,pass,output);
}
static void si_install(void){
    static bool tried;
    if(tried||!base)return;
    tried=true;
    if(!((U(base,SI_DRAW)==0xe92d4800&&U(base,SI_DRAW+4)==0xe5d0c046)||U(base,SI_DRAW)==0xe51ff004)){
        forge_log(2,"[silk] draw site mismatch, no silk lines");
        return;
    }
    forge_hook_create((void*)(uintptr_t)(base+SI_DRAW),(void*)si_draw,(void**)&si_draw_orig);
}
