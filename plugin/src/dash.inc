/* R12 wiredash: cast, pull, hang, air dodge, landing, Wirefall, and the scroll swap
 * with the sword on the back. Included by driver.inc after air.inc.
 *
 * Flow and numbers after the free MHGU-Rise-Style-Hammer (rise_hammer/field.inc,
 * rise_charge_blade/wiredash.inc): the hunter is thrown at an anchor point at a
 * fixed speed without gravity for a part of the way, then falls at -1.5. Windows of
 * the landings are Rise's (player tree nodes 1860-1891, 689-698, 1187-1194, 466,
 * 1088, 2895). Not done: wall run, sideways slides of the slide landing. */
enum { DW_HIGH, DW_LOW, DW_AIM, DW_FALL };
enum { DWC_NONE, DWC_HIGH, DWC_LOW, DWC_AIM, DWC_SWAP, DWC_DRAW, DWC_THRUST, DWC_ROLL, DWC_STOP };
enum { DW_BUFFER=20, DW_RECAST=350, DW_RECAST_AIM=480, DW_RECAST_FALL=960, DW_STAMINA=150,
       DW_CAM=0x184d750, DW_SPEND_STAMINA=0x2a5ce4, DW_START_HOLD=0x2798, DW_NEVER=9999 };
static struct {
    unsigned kind,cmd,keys,wait;
    bool air,pulling,standing;
    float anchor[3],age,fall,release,partial,cmd_age;
    uint16_t heading;
    float ask;                  /* Wirefall asked for, ticks left */
    Word run_actor;unsigned run_ticks,run_prior;
} dw;
static bool dw_is(unsigned s){return s>=DS_D_HM&&s<=DS_D_SWR;}
static bool dw_casting(unsigned s){return s>=DS_D_HM&&s<=DS_D_AA;}
static bool dw_landing(unsigned s){return s>=DS_D_L70&&s<=DS_D_SW;}

static const struct { float reach,speed,lift,elevation; } dw_paths[2][3]={
    {{800,40,.25f,42},{1000,55,.32f,5},{800,40,.4f,0}},
    {{1500,55,.32f,5},{1500,55,.32f,-20},{1000,40,.8f,0}}
};
static float dw_step(Word a){float s=F(a,0x1c);return s>0.f&&s<=6.f?s:1.f;}
static float dw_length(float x,float y,float z){
    float square=x*x+y*y+z*z,root;
    __asm__("vsqrt.f32 %0, %1":"=t"(root):"t"(square));
    return root;
}
static float dw_sin(uint16_t h){return wb_sine((float)h/65536.f);}
static float dw_cos(uint16_t h){return wb_sine((float)h/65536.f+.25f);}
static float dw_atan(float ratio){
    float x=ratio<0.f?-ratio:ratio,offset=0.f;
    bool outside=x>1.f;
    if(outside)x=1.f/x;
    if(x>.414213562f){x=(x-1.f)/(x+1.f);offset=.785398163f;}
    float s=x*x,y=offset+x*(1.f+s*(-1.f/3.f+s*(1.f/5.f+s*(-1.f/7.f+s*(1.f/9.f-s/11.f)))));
    if(outside)y=1.570796327f-y;
    return ratio<0.f?-y:y;
}
/* where the stick points, else ahead */
static uint16_t dw_intent(Word a){
    if(H(a,DR_STICK)<50)return H(a,DR_YAW);
    Word before=U(a,DR_WANT);
    call(DR_INTENT,a,0,0,0);
    uint16_t want=H(a,DR_WANT);
    U(a,DR_WANT)=before;
    return want;
}
static void dw_face(Word a,uint16_t yaw){H(a,DR_WANT)=H(a,DR_YAW)=yaw;}
static void dw_tire(Word a){
    typedef void (__attribute__((pcs("aapcs-vfp"))) *Cost)(Word,float);
    ((Cost)(uintptr_t)(base+DW_SPEND_STAMINA))(a,-(float)DW_STAMINA);
}
/* Sunbreak's own aiming ray rebuilt round the hunter (wire_reticle_direction in
 * wiredash.inc): 6.37 m boom, 0.30 m up, mark 2.7 degrees under the centre. */
static void dw_reticle(Word a,bool air,float reach,uint16_t heading,float d[3]){
    float flat=dw_length(d[0],0.f,d[2]);
    float fx=flat>.001f?d[0]/flat:dw_sin(heading),fz=flat>.001f?d[2]/flat:dw_cos(heading),py=d[1];
    if(!air&&py>.34169f){
        float range=(py-.34169f)/(.81933f-.34169f);
        if(range>1.f)range=1.f;
        float turn=range*5.49f/360.f,sine=wb_sine(turn),cosine=wb_sine(turn+.25f),lower=py*cosine-flat*sine;
        flat=flat*cosine+py*sine;
        py=lower;
    }
    float sx=dw_sin(H(a,DR_YAW)),sz=dw_cos(H(a,DR_YAW)),back=-637.f*flat-30.f*py;
    float eye[3]={back*fx-17.f*sx-.5f*sz,170.f+30.f*flat-637.f*py,back*fz-17.f*sz+.5f*sx};
    float along=flat*.9988929f+py*.0470426f;
    float ray[3]={fx*along,py*.9988929f-flat*.0470426f,fz*along};
    float dot=eye[0]*ray[0]+eye[1]*ray[1]+eye[2]*ray[2];
    float square=dot*dot+reach*reach-eye[0]*eye[0]-eye[1]*eye[1]-eye[2]*eye[2],root;
    if(!(square>0.f))return;
    __asm__("vsqrt.f32 %0, %1":"=t"(root):"t"(square));
    for(unsigned i=0;i<3;i++)d[i]=(eye[i]+ray[i]*(root-dot))/reach;
    /* GU's camera stands elsewhere: mark and dash 4.5 degrees higher (own value) */
    flat=dw_length(d[0],0.f,d[2]);
    if(flat>.2f){
        float up=d[1]*.9969173f+flat*.0784591f,rest=(flat*.9969173f-d[1]*.0784591f)/flat;
        d[0]*=rest;d[2]*=rest;d[1]=up;
    }
}
/* where the aimed dash goes: direction from the hunter; false = no camera */
static bool dw_aim(Word a,bool air,float reach,uint16_t *heading,float d[3]){
    Word m=U(base,DW_CAM),cam=m?U(m,0x54):0;
    if(!cam)return false;
    for(unsigned i=0;i<3;i++)d[i]=F(cam,0x60+4*i)-F(cam,0x40+4*i);
    float n=dw_length(d[0],d[1],d[2]);
    if(!(n>.001f))return false;
    for(unsigned i=0;i<3;i++)d[i]/=n;
    if(d[2]==0.f)*heading=d[0]>0.f?16384:d[0]<0.f?49152:*heading;
    else *heading=(uint16_t)((int)(dw_atan(d[0]/d[2])*(32768.f/3.14159265f))+(d[2]<0.f?32768:0));
    dw_reticle(a,air,reach,*heading,d);
    return true;
}
/* That point on the screen, from the middle, right and down, in screen heights.
 * Camera: +0x3c vertical angle in degrees, +0x40 eye, +0x60 target
 * (harvest_camera, harvest_project in world_harvest_camera.inc). */
static bool dw_sight(Word a,float out[2]){
    bool air=B(a,DR_AIR)==2;
    float reach=dw_paths[air][DW_AIM].reach,d[3],f[3],side[3],up[3],v[3];
    uint16_t heading=H(a,DR_YAW);
    if(!dw_aim(a,air,reach,&heading,d))return false;
    Word cam=U(U(base,DW_CAM),0x54);
    float angle=F(cam,0x3c);
    if(!(angle>1.f&&angle<170.f))return false;
    for(unsigned i=0;i<3;i++){
        f[i]=F(cam,0x60+4*i)-F(cam,0x40+4*i);
        v[i]=F(a,BR_POS_X+4*i)+d[i]*reach-F(cam,0x40+4*i);
    }
    float n=dw_length(f[0],f[1],f[2]);
    for(unsigned i=0;i<3;i++)f[i]/=n;
    n=dw_length(f[0],0.f,f[2]);
    if(!(n>.001f))return false;
    side[0]=-f[2]/n;side[1]=0.f;side[2]=f[0]/n;
    up[0]=-f[1]*side[2];up[1]=side[2]*f[0]-side[0]*f[2];up[2]=side[0]*f[1];
    float x=0.f,y=0.f,z=0.f;
    for(unsigned i=0;i<3;i++){x+=v[i]*side[i];y+=v[i]*up[i];z+=v[i]*f[i];}
    if(!(z>2.f))return false;
    float scale=.5f*wb_sine(angle/720.f+.25f)/wb_sine(angle/720.f)/z;
    out[0]=x*scale;out[1]=-y*scale;
    return out[0]>-.9f&&out[0]<.9f&&out[1]>-.5f&&out[1]<.5f;
}
/* sets the anchor and the heading; the cast state, 0 = not now */
static unsigned dw_target(Word a,unsigned kind,bool standing){
    static const uint8_t casts[3][3]={{DS_D_HM,DS_D_LM,DS_D_AM},{DS_D_HS,DS_D_LS,DS_D_AM},{DS_D_AH,DS_D_AL,DS_D_AA}};
    if(!wb_ready()){forge_log(1,"[dash] no bug ready");return 0;}
    dw.air=B(a,DR_AIR)==2;
    uint16_t heading=dw_intent(a);
    float reach=dw_paths[dw.air][kind].reach,d[3]={dw_sin(heading),0.f,dw_cos(heading)};
    if(kind==DW_AIM){
        if(!dw_aim(a,dw.air,reach,&heading,d))return 0;
    }else{
        float elevation=dw_paths[dw.air][kind].elevation,ny=F(a,0x1084);
        if(!dw.air&&ny>.01f){                   /* follow the slope */
            elevation-=dw_atan((d[0]*F(a,0x1080)+d[2]*F(a,0x1088))/ny)*(180.f/3.14159265f);
            float low=kind==DW_LOW?-45.f:0.f;
            elevation=elevation<low?low:elevation>45.f?45.f:elevation;
        }
        float turn=elevation/360.f;
        if(turn<0.f)turn+=1.f;
        float flat=wb_sine(turn+.25f);
        d[0]*=flat;d[2]*=flat;d[1]=wb_sine(turn);
    }
    for(unsigned i=0;i<3;i++)dw.anchor[i]=F(a,BR_POS_X+4*i)+d[i]*reach;
    dw.kind=kind;dw.heading=heading;
    return casts[dw.air?2:standing?1:0][kind];
}
static void dw_put_away(Word a){if(B(a,BR_DRAWN)&1)call(DR_DRAW,a,0,0,0);}
/* the state's clip is bound: what goes with its start */
static void dw_began(Word a,unsigned to){
    dw.age=0.f;dw.cmd=dw.keys=0;dw.pulling=false;dw.partial=0.f;
    if(to==DS_SWAP||to==DS_D_SW||to==DS_D_SWR){
        scroll_use(!scroll_blue);
        forge_log(1,"[wire] scroll=%s skills=%u",scroll_blue?"blue":"red",skills);
    }
    if(!dw_is(to))return;
    float step=dw_step(a);
    dw_put_away(a);
    dw_face(a,dw.heading);
    if(dw_casting(to)){
        dw.fall=0.f;
        wb_spend(dw.kind==DW_AIM?DW_RECAST_AIM:DW_RECAST,false);
        if(to==DS_D_AH||to==DS_D_AL)af_impulse(a,dw.heading,18.f+.4f*step,8.f,-.8f);
        else if(to==DS_D_AA)af_impulse(a,dw.heading,10.f+.24f*step,.8f,-.48f);
    }else if(to==DS_D_WF){
        dw.fall=0.f;
        dr_unhurt(a,24.f);
        dw_tire(a);
        wb_spend(DW_RECAST_FALL,true);
        if(dw.air)af_impulse(a,dw.heading,5.f,7.f,-.3f);
        else af_impulse(a,dw.heading,1.f,5.f,-.1f);
    }
    forge_log(1,"[dash] state=%u kind=%u air=%u yaw=%u anchor=%d,%d,%d from=%d,%d,%d",to,dw.kind,dw.air,dw.heading,
        (int)dw.anchor[0],(int)dw.anchor[1],(int)dw.anchor[2],(int)F(a,BR_POS_X),(int)F(a,BR_POS_X+4),(int)F(a,BR_POS_X+8));
}
/* next state of a dash that is running */
static bool dw_go(Word a,unsigned to,unsigned start,unsigned blend){
    dr_go(a,to,start,blend,false);
    if(dr.state!=to||dr.leave)return false;
    dw.age=0.f;
    if(dw_is(to))dw_put_away(a);
    if(to==DS_D_L74)F(a,DR_RATE)=F(a,DR_RATE2)=1.3f;    /* land_large_wait plays at 1.3 */
    return true;
}
/* Take the hunter over from GU. Its attack start wants a drawn sword (as af_take). */
static bool dw_launch(Word a,unsigned to){
    uint8_t mode=B(a,DR_AIR),jump=B(a,AF_JUMP);
    bool drawn=B(a,BR_DRAWN)&1;
    float v[4];
    for(unsigned i=0;i<4;i++)v[i]=F(a,i<3?AF_VELOCITY+4*i:AF_GRAVITY);
    if(mode)af_begin(a);
    if(!drawn)call(DR_DRAW,a,1,0,0);
    dr_force=to;
    call(DR_REQUEST,a,16,DR_ENTRY,0);
    if(H(a,BR_GROUP)!=16){
        dr_force=0;
        if(mode){fly.on=false;B(a,DR_AIR)=mode;B(a,AF_JUMP)=jump;}
        if(!drawn)call(DR_DRAW,a,0,0,0);
        forge_log(1,"[dash] refused g=%u act=%u state=%u",H(a,BR_GROUP),H(a,BR_ACTION),to);
        return false;
    }
    if(mode){
        af_begin(a);
        for(unsigned i=0;i<4;i++)F(a,i<3?AF_VELOCITY+4*i:AF_GRAVITY)=v[i];
        fly.applied=v[3];
    }
    return true;
}

/* Buttons into one command. On the ground ZL+X and ZL+A wait a moment for each other,
 * both together are the scroll swap. */
static void dw_input(Word held,Word edge,bool ground,float step){
    dw.cmd_age+=step;
    if(dw.cmd&&dw.cmd_age>(float)DW_BUFFER)dw.cmd=0;
    unsigned c=0;
    if(held&PAD_L){dw.cmd=dw.keys=0;return;}
    if(held&PAD_ZL){
        if(edge&(PAD_X|PAD_A)){if(!dw.keys)dw.wait=0;dw.keys|=edge&(PAD_X|PAD_A);}
        if(edge&PAD_ZR){c=DWC_AIM;dw.keys=0;}
    }else if(edge&PAD_X)c=DWC_DRAW;
    else if(edge&(PAD_ZR|PAD_R))c=DWC_THRUST;
    else if(edge&PAD_A)c=DWC_STOP;
    if(edge&PAD_B)c=DWC_ROLL;
    if(dw.keys&&!c){
        if(ground&&((dw.keys|held)&(PAD_X|PAD_A))==(PAD_X|PAD_A)){c=DWC_SWAP;dw.keys=0;}
        else if(!ground||++dw.wait>DR_CHORD){c=dw.keys&PAD_A?DWC_LOW:DWC_HIGH;dw.keys=0;}
    }
    if(c){dw.cmd=c;dw.cmd_age=0.f;}
}
static void dw_done(Word a){
    bool run=H(a,DR_STICK)>=50;
    if(run)dw_face(a,dw_intent(a));
    dr_exit(a,0,"dash");
    if(run&&!dr.leave){dw.run_actor=a;dw.run_ticks=4;dw.run_prior=0;}
}
/* the cast is over: off to the anchor */
static void dw_pull(Word a){
    static const uint8_t starts[2][3]={{DS_D_FH,DS_D_FL,DS_D_FA},{DS_D_FU,DS_D_FD,DS_D_FA}};
    unsigned entry=dr.state==DS_D_HS?7:dr.state==DS_D_LS?5:0;
    float speed=dw_paths[dw.air][dw.kind].speed,d[3];
    for(unsigned i=0;i<3;i++)d[i]=dw.anchor[i]-F(a,BR_POS_X+4*i);
    float distance=dw_length(d[0],d[1],d[2]),factor=distance>.001f?speed/distance:0.f;
    if(!dw_go(a,starts[dw.air][dw.kind],entry,entry?0:dw.kind==DW_AIM?10:2))return;
    dw.release=distance*dw_paths[dw.air][dw.kind].lift/speed;
    dw.pulling=true;dw.partial=0.f;dw.fall=0.f;
    af_impulse(a,dw.heading,d[1]*factor,0.f,0.f);
    F(a,AF_VELOCITY)=d[0]*factor;F(a,AF_VELOCITY+8)=d[2]*factor;
}
/* no gravity up to the release, -1.5 from there; the tick in between is split */
static void dw_pull_physics(Word a,float step){
    float past=dw.age-dw.release;
    if(past>=0.f){
        F(a,AF_VELOCITY+4)+=dw.partial;
        dw.partial=0.f;
        fly.applied=F(a,AF_GRAVITY)=-1.5f;
    }else if(past+step>0.f){
        float part=(past+step)/step;
        fly.applied=F(a,AF_GRAVITY)=-1.5f*part*part;
        dw.partial=-1.5f*(past+step)*(1.f-part);
    }
}
static void dw_land(Word a){
    bool move=H(a,DR_STICK)>=50;
    unsigned size,s=dr.state;           /* 0 light, 1 middle, 2 large, 3 slide */
    if(dw.pulling){
        float t=dw.age-dw.release;
        size=dw.air?(t>=40.f?2:dw.kind==DW_HIGH?3:1):
            dw.kind==DW_HIGH?(t>=60.f?2:1):dw.kind==DW_LOW?(t>=40.f?2:3):t>=24.f?1:3;
    }else if(s==DS_D_OFF||s==DS_D_OFFL)size=dw.fall>=110.f?2:dw.fall>=50.f?1:0;
    else size=dw.fall>=((s==DS_D_WF2||s==DS_D_WFL)&&!dw.air?70.f:80.f)?2:1;
    unsigned to=size==3?DS_D_L4:size==2?(move?DS_D_L8:DS_D_L74):size?(move?DS_D_L73:DS_D_L72):move?DS_D_L71:DS_D_L70;
    af_log(a,"dash land");
    af_end(a,true,false);
    dw.pulling=false;
    if(move&&size<3)dw_face(a,dw_intent(a));
    dw_go(a,to,0,size?6:4);
}
/* out of the air with the sword: X charged slash, ZR thrust */
static void dw_attack(Word a,unsigned to){
    bool hang=dr.state==DS_D_HANG||dr.state==DS_D_HANGL;
    dw_face(a,dw_intent(a));
    if(dw.pulling){             /* never keep the part without gravity */
        F(a,AF_VELOCITY+4)+=dw.partial;
        fly.applied=F(a,AF_GRAVITY)=-1.5f;
    }
    dw.pulling=false;
    call(DR_DRAW,a,1,0,0);
    dr.hunt=false;
    dr_go(a,to,0,10,false);
    if(dr.state!=to||dr.leave)return;
    fly.age=0.f;
    if(to==DS_FT)af_state(a,to);
    else if(hang)af_impulse(a,H(a,DR_YAW),3.f,1.f,-1.f);
}
static void dw_dodge(Word a){
    dw_face(a,dw_intent(a));
    if(!dw_go(a,DS_D_DODGE,0,6))return;
    dw.pulling=false;dw.fall=0.f;
    dr_unhurt(a,8.f);
    dw_tire(a);
    af_impulse(a,H(a,DR_YAW),15.f,20.f,-.8f);
}
/* when a command opens in the air */
static unsigned dw_air_gate(unsigned s,unsigned cmd){
    bool hang=s==DS_D_HANG,loop=s==DS_D_FHL||s==DS_D_FLL||s==DS_D_FAL||s==DS_D_FUL||s==DS_D_FDL;
    switch(cmd){
        case DWC_HIGH:case DWC_LOW:case DWC_AIM:return dw.pulling&&dw.age<dw.release?DW_NEVER:0;
        case DWC_DRAW:case DWC_THRUST:
            if(s==DS_D_DODGE)return 40;
            if(hang||s==DS_D_WF2)return 30;
            return dw.pulling&&!loop?(cmd==DWC_DRAW?10:6):0;
        case DWC_ROLL:return dw.pulling||s==DS_D_HANGL?0:hang?10:DW_NEVER;
        case DWC_STOP:return dw.pulling||s==DS_D_HANGL?0:hang?30:DW_NEVER;
        default:return DW_NEVER;
    }
}
static void dw_release(Word a,bool timeout){
    bool back=!timeout&&dr_backwards(a);
    if(!dw_go(a,DS_D_OFF,0,6))return;
    dw.fall=0.f;
    if(timeout)af_impulse(a,H(a,DR_YAW),1.8f,1.f,-1.f);
    else if(back)af_impulse(a,H(a,DR_YAW),7.f,-5.f,-1.2f);
    else af_impulse(a,H(a,DR_YAW),10.f,5.f,-1.2f);
}
static void dw_cast(Word a,unsigned cmd){
    unsigned to=dw_target(a,cmd-DWC_HIGH,false);
    dw.cmd=0;
    if(!to)return;
    dr_go(a,to,0,10,false);
    if(dr.state==to&&!dr.leave)dw_began(a,to);
}
static void dw_aloft(Word a,float f,float step,bool end){
    unsigned s=dr.state,cmd=dw.cmd;
    bool hang=s==DS_D_HANG||s==DS_D_HANGL;
    if(!af_flying(a)){dr_exit(a,0,"dash air");return;}
    dw.fall+=step;fly.age=dw.fall;
    if(!hang&&dw.fall>1.f&&af_ground(a)){dw_land(a);return;}
    if(!hang&&dw.fall>480.f){dr_exit(a,0,"dash far");return;}
    if(dw.pulling)dw_pull_physics(a,step);
    if(cmd&&f>=(float)dw_air_gate(s,cmd)){
        switch(cmd){
            case DWC_HIGH:case DWC_LOW:case DWC_AIM:dw_cast(a,cmd);return;
            case DWC_DRAW:dw.cmd=0;dw_attack(a,DS_WC);return;
            case DWC_THRUST:dw.cmd=0;dw_attack(a,DS_FT);return;
            case DWC_ROLL:
                if(H(a,DR_STICK)>=50){
                    dw.cmd=0;
                    if(F(a,0x13e0)>=(float)DW_STAMINA){dw_dodge(a);return;}
                }else if(!hang)dw.cmd=0;
                else if(s==DS_D_HANGL||f>=30.f){dw.cmd=0;dw_release(a,false);return;}
                break;
            default:
                dw.cmd=0;
                if(hang)dw_release(a,false);
                else if(dw_go(a,DS_D_HANG,0,10)){
                    dw.pulling=false;dw.fall=0.f;
                    af_impulse(a,H(a,DR_YAW),0.f,0.f,0.f);
                }
                return;
        }
    }
    if(hang&&dw.age>=600.f){dw_release(a,true);return;}
    if(!end)return;
    unsigned next=dr_states[s].next;
    if(next==s)return;
    float age=dw.age;
    if(dw_go(a,next,0,s==DS_D_DODGE?10:0))dw.age=age;       /* one flight, one hang */
}
/* windows of the ground states: sword or swap-in charge, wires and swap, roll, stick */
static const uint8_t dw_ground[DS_D_SW-DS_D_L70+1][4]={
    {0,10,20,8},{8,8,8,8},{0,10,20,20},{10,10,10,10},   /* 70 71 72 73 */
    {80,80,80,80},{50,50,50,50},{20,40,40,60},          /* 74 8 4 */
    {70,70,70,70}                                       /* 250 */
};
static void dw_stand(Word a,float f,bool end){
    const uint8_t *open=dw_ground[dr.state-DS_D_L70];
    unsigned cmd=dw.cmd;
    switch(cmd){
        case DWC_HIGH:case DWC_LOW:case DWC_AIM:if(f>=(float)open[1]){dw_cast(a,cmd);return;}break;
        case DWC_SWAP:
            if(f<(float)open[1])break;
            dw.cmd=0;
            dw.heading=H(a,DR_YAW);
            if(dw_go(a,dr.state==DS_D_L70||dr.state==DS_D_L72||dr.state==DS_D_L74||dr.state==DS_D_SW?DS_D_SW:DS_D_SWR,0,10))dw_began(a,dr.state);
            return;
        case DWC_DRAW:
            if(f<(float)open[0])break;
            dw.cmd=0;
            call(DR_DRAW,a,1,0,0);
            grip_from_back=true;
            dw_face(a,dw_intent(a));
            dr_go(a,skills&SK_SURGE?DS_V1D:DS_C1D,0,4,false);
            return;
        case DWC_ROLL:
            if(f<(float)open[2])break;
            dw.cmd=0;
            dw_face(a,dw_intent(a));
            dr_exit(a,6,"dash roll");
            return;
        case DWC_THRUST:case DWC_STOP:dw.cmd=0;break;
        default:break;
    }
    if(end||(f>=(float)open[3]&&H(a,DR_STICK)>=50&&!dw.cmd&&!dw.keys))dw_done(a);
}
static float dw_lift_at(float f){
    const unsigned last=sizeof dw_lift/sizeof *dw_lift-1;
    float t=f-(float)DW_LIFT_FROM;
    if(t<=0.f)return 0.f;
    if(t>=(float)last)return dw_lift[last];
    unsigned i=(unsigned)t;
    return dw_lift[i]+(dw_lift[i+1]-dw_lift[i])*(t-(float)i);
}
static void dw_update(Word a,Word held,Word edge,float f){
    unsigned s=dr.state,frames=mot_frames(dr_states[s].mot);
    float step=dw_step(a);
    bool end=f+1.f>=(float)frames||dr.ticks>=frames-dr.start+DR_STALL;
    dr.cmd=dr.wait=dr.want=0;
    dw.age+=step;
    dw_input(held,edge,dw_landing(s),step);
    if(dw_casting(s)){
        /* the last part of the standing high cast already leaves the ground */
        if(s==DS_D_HS&&f>=(float)DW_LIFT_FROM){
            float up=(dw_lift_at(f+step)-dw_lift_at(f))/step;
            if(!af_flying(a))af_impulse(a,dw.heading,up,0.f,0.f);
            else F(a,AF_VELOCITY+4)=up;
        }
        if(s==DS_D_AM&&f>=6.f&&!af_flying(a))af_impulse(a,dw.heading,6.5f+.14f*step,.6f,-.28f);
        if(end)dw_pull(a);
        return;
    }
    if(s==DS_D_WF){
        if(f<20.f&&H(a,DR_STICK)>=50)dw_face(a,dw_intent(a));
        if(end&&dw_go(a,DS_D_WF2,0,dw.air?0:10)){dw.fall=0.f;af_impulse(a,H(a,DR_YAW),15.f,20.f,-.8f);}
        return;
    }
    if(s==DS_D_SWR){if(end)dw_go(a,DS_D_SW,41,0);return;}
    if(dw_landing(s))dw_stand(a,f,end);
    else dw_aloft(a,f,step,end);
}

/* --- out of GU's own states --------------------------------------------- */
static bool dw_allowed(Word a){
    return a&&U(a,0)==base+BR_VT&&!dr_on&&fl_orig&&af_floor_orig&&wb.quest&&a==wb.actor&&
        (int16_t)H(a,0x13d6)>0&&rise_owns_greatsword()&&!forge_graphics_isMenuOpen();
}
/* standing, walking or running with the sword on the back (hammer field_ready) */
static bool dw_ready(Word a){
    if(!dw_allowed(a)||B(a,DR_AIR)||(B(a,BR_DRAWN)&1))return false;
    unsigned g=H(a,BR_GROUP),n=H(a,BR_ACTION);
    return (g==1&&!n)||(g==2&&(n<=5||n==9||n==11||n==12||n==13||n==15));
}
/* The chord is ours: GU must not draw on the X in it (hammer.c:848). */
static bool dw_owns(Word a){
    if(!dw_ready(a))return false;
    Word held=pad_held();
    return (held&PAD_ZL)&&!(held&PAD_L)&&((held|pad_pressed())&(PAD_X|PAD_A|PAD_ZR));
}
/* true: GU's tick is left out */
static bool dw_idle(Word a){
    bool jump=dw_allowed(a)&&H(a,BR_GROUP)==4&&B(a,DR_AIR)==2&&!(B(a,BR_DRAWN)&1)&&!af_ground(a)&&
        (H(a,BR_ACTION)<=1||H(a,BR_ACTION)==14);
    Word held=pad_held();
    if((!jump&&!dw_ready(a))||(!(held&PAD_ZL)&&!dw.keys)||(held&PAD_L)||dr_force){if(!dr_on)dw.cmd=dw.keys=0;return false;}
    dw_input(held,held&PAD_ZL?pad_pressed()&(PAD_X|PAD_A|PAD_ZR):0,!jump,dw_step(a));
    unsigned cmd=dw.cmd,n=H(a,BR_ACTION),to=0;
    if(!cmd)return dw.keys!=0;
    dw.cmd=0;
    if(cmd==DWC_SWAP){
        dw.heading=H(a,DR_YAW);
        to=H(a,BR_GROUP)==2&&(n==2||n==12||n==13||n==15)?DS_D_SWR:DS_D_SW;
    }else if(cmd<=DWC_AIM)to=dw_target(a,cmd-DWC_HIGH,H(a,BR_GROUP)==1&&H(a,DR_STICK)<50);
    return to&&dw_launch(a,to);
}
enum { DW_ASK=120 };
/* damage in which the Wirefall may start (wire_recovery_motions, valid_reaction) */
static bool dw_reeling(Word a){
    static const struct { uint8_t action; uint16_t motion; uint8_t mode,phase,previous,first,end; } rows[]={
        {2,0x110,0,2,0,34,76},{3,0x107,0,2,0,58,92},{119,0x107,4,1,4,0,92},{120,0x110,4,1,5,0,76}};
    unsigned n=H(a,BR_ACTION),mode=B(a,DR_AIR),phase=B(a,DR_PHASE),clip=H(a,BR_MOTION);
    float f=F(a,BR_CLOCK);
    if(n==4||n==5)return mode==2?!af_ground(a)&&phase==1&&clip==(n==4?0x10e:0x114):
        mode==4&&phase==2&&clip==(n==4?0x106:0x109);
    if(n==25)return mode==4&&((phase==2&&clip==0x11c)||(phase==3&&clip==0x11d));
    for(unsigned i=0;i<sizeof rows/sizeof *rows;i++)
        if(rows[i].action==n&&rows[i].motion==clip&&rows[i].mode==mode&&rows[i].phase==phase&&
           (!rows[i].previous||(H(a,0x2508)==64&&H(a,0x250c)==rows[i].previous))&&
           f>=(float)rows[i].first&&f<(float)rows[i].end)return true;
    return false;
}
static void dw_recover(Word a){
    if(!a||H(a,BR_GROUP)!=64||!dw_allowed(a)){dw.ask=0.f;return;}
    Word held=pad_held(),edge=pad_pressed();
    unsigned n=H(a,BR_ACTION);
    /* Pressed early it waits for the first frame that allows it, for as long as this
     * hit lasts (the reference drops it after 7 ticks); held down it stays asked. */
    if((held&(PAD_ZL|PAD_B))==(PAD_ZL|PAD_B)){
        if(edge&(PAD_ZL|PAD_B)){
            static unsigned logs;
            dw.ask=DW_ASK;
            if(logs<60){logs++;forge_log(1,"[dash] wirefall asked in 64:%u mode=%u phase=%u clip=%x f=%u bug=%u",
                n,B(a,DR_AIR),B(a,DR_PHASE),H(a,BR_MOTION),(unsigned)F(a,BR_CLOCK),wb_ready());}
        }else if(dw.ask<2.f)dw.ask=2.f;
    }
    if(dw.ask<=0.f)return;
    dw.ask-=dw_step(a);
    if(!dw_reeling(a)||!wb_ready())return;
    bool front=n==2||n==4||n==25||n==119;
    dw.air=B(a,DR_AIR)==2;dw.kind=DW_FALL;
    dw.heading=dw_intent(a);
    if(front&&H(a,DR_STICK)<50)dw.heading=(uint16_t)(dw.heading+0x8000);
    dw.ask=0.f;
    if(dw_launch(a,DS_D_WF))forge_log(1,"[dash] wirefall from 64:%u air=%u",n,dw.air);
}
/* A landing on the move already had its run-up: skip GU's start hold once
 * (hammer resume_run). */
static void dw_resume(Word a){
    if(!dw.run_actor)return;
    unsigned g=a?H(a,BR_GROUP):0,n=a?H(a,BR_ACTION):0;
    if(dw.run_actor!=a||!dw_ready(a)||!dw.run_ticks--){dw.run_actor=0;return;}
    if(!dw.run_prior&&g==1&&!n&&H(a,BR_MOTION)==1&&F(a,BR_CLOCK)<=3.f)return;
    if(g==2&&(n==1||n==2||n==13)&&B(a,DR_PHASE)==1&&F(a,BR_CLOCK)<=3.f&&(H(a,BR_MOTION)==3||H(a,BR_MOTION)==38)){
        if(n!=dw.run_prior&&F(a,DW_START_HOLD)>0.f&&F(a,DW_START_HOLD)<=20.f)F(a,DW_START_HOLD)=0.f;
        dw.run_prior=n;
        if(n==2)return;
    }
    dw.run_actor=0;
}
/* The thread of this moment for silk_tick.inc: joint and far end. */
static bool dw_thread(Word a,unsigned *joint,float end[3]){
    unsigned s=dr.state;
    float f=F(a,BR_CLOCK),t=1.f,to[3];
    if(!dw_is(s))return false;
    *joint=8;
    for(unsigned i=0;i<3;i++)to[i]=dw.anchor[i];
    if(dw_casting(s)){
        float from=s==DS_D_HS?13.f:s==DS_D_HM?7.f:s==DS_D_AH?5.f:10.f;
        if(f<from)return false;
        t=(f-from)/10.f;
    }else if(s==DS_D_HANG||s==DS_D_HANGL){
        for(unsigned i=0;i<3;i++)to[i]=F(a,BR_POS_X+4*i)+(i==1?217.f:0.f);
    }else if(s==DS_D_WF){
        if(f<12.f)return false;
        *joint=12;t=(f-12.f)/10.f;
        to[0]=F(a,BR_POS_X)+dw_sin(H(a,DR_YAW))*600.f;to[1]=F(a,BR_POS_X+4)+250.f;to[2]=F(a,BR_POS_X+8)+dw_cos(H(a,DR_YAW))*600.f;
    }else if(!dw.pulling||dw.age>=dw.release)return false;
    if(t>1.f)t=1.f;
    Word hand=si_joint(a,*joint);
    if(!hand)return false;
    for(unsigned i=0;i<3;i++){float h=F(hand,48+4*i);end[i]=h+(to[i]-h)*t;}
    return true;
}
