/* R11 the Hunting Edge and the aerial attacks, on flight.inc. Included by
 * driver.inc after dr_go(). Numbers are node numbers of GreatSword.motfsm2. */
static bool af_is(unsigned s){return (s>=DS_HE_J&&s<=DS_FTL)||(s>=DS_WC&&s<=DS_WRL);}
/* charges in the air: GreatSwordAddTameTimeJump instead of AddTameTime (3844, 3853,
 * 3885, 3886, 4052-4054). Its rate is in Rise's code, not in the data: 1.5 is ours,
 * so that level 3 (GU: about 113) comes in the 85 ticks after a wiredash jump. */
static const float af_quick=1.5f;
static bool af_charging(unsigned s){
    return s==DS_AC||s==DS_ACL||s==DS_TC||s==DS_TCL||s==DS_WC||s==DS_WCL;
}


/* velocity a state sets as it begins */
static void af_state(Word a,unsigned to){
    uint16_t yaw=H(a,DR_YAW);
    switch(to){
        case DS_HE_J:af_impulse(a,yaw,30.f,20.f,-1.16f);break;              /* 3840 */
        case DS_HE_K:                                                       /* 3849, 3850 */
            dr.lever=H(a,DR_STICK)>=50;
            if(dr.lever){
                Word before=U(a,DR_WANT);
                call(DR_INTENT,a,0,0,0);
                yaw=H(a,DR_WANT);
                U(a,DR_WANT)=before;
                H(a,DR_WANT)=H(a,DR_YAW)=yaw;
            }
            dr.asked=false;
            af_impulse(a,yaw,0.f,0.f,0.f);                                  /* hangs on the blow until the jump */
            break;
        case DS_TR:af_impulse(a,yaw,-.6f,0.f,-.5f);break;                   /* 3855 */
        case DS_FT:af_impulse(a,yaw,10.f,5.f,-1.4f);break;                  /* 4019 */
        default:break;
    }
}
/* next state; keep >= 0: the hit that is out stays so many frames (0 = as it is) */
static void af_go(Word a,unsigned to,unsigned start,unsigned blend,int keep){
    gh_carry=keep;
    dr_go(a,to,start,blend,false);
    gh_carry=-1;
    if(dr.state==to&&!dr.leave)af_state(a,to);
}
static void af_land(Word a,unsigned to,unsigned start,unsigned blend,int keep){
    af_log(a,"land");
    af_end(a,true,false);
    af_go(a,to,start,blend,keep);
}
/* one tick of a state in the air; false = a ground state */
static bool af_update(Word a,Word held,Word edge,float f){
    unsigned s=dr.state;
    if(!af_is(s))return false;
    dr.cmd=dr.wait=0;dr.want=0;
    float step=F(a,0x1c);
    fly.age+=step>0.f&&step<=6.f?step:1.f;
    if(!af_flying(a)||fly.age>(float)AF_MAX){dr_exit(a,0,"air");return true;}
    unsigned frames=mot_frames(dr_states[s].mot);
    bool end=f+1.f>=(float)frames||dr.ticks>=frames-dr.start+DR_STALL,ground=af_ground(a),lever=H(a,DR_STICK)>=50;
    Word key=s==DS_TC||s==DS_TCL?PAD_ZR|PAD_R:PAD_X;
    bool down=(held&key)!=0;
    switch(s){
        case DS_HE_J:                                                       /* 3840 */
            if(gh.landed)af_go(a,DS_HE_K,0,0,-1);
            else if(ground)af_land(a,DS_HE_L,104,3,22);
            else if(end)af_go(a,DS_HE_F,0,10,0);
            break;
        case DS_HE_F:if(ground)af_land(a,DS_HE_L,105,10,21);break;          /* 3841 */
        case DS_HE_K:{
            if(!dr.kept&&f>=(dr.lever?24.f:16.f)){
                dr.kept=true;
                af_impulse(a,H(a,DR_YAW),dr.lever?26.f:26.4f,dr.lever?8.f:0.f,-.8f);
                break;
            }
            if(f>=30.f){
                /* pressed from 30 on, or held at 30 (CmdType 2/8, 15/174) */
                Word want=edge|(dr.asked?0:held);
                dr.asked=true;
                if(want&PAD_X){af_go(a,DS_AC,0,10,-1);break;}
                if(want&(PAD_ZR|PAD_R)){af_go(a,DS_TC,0,10,-1);break;}
            }
            if(dr.kept&&ground)af_land(a,DS_LS,0,10,-1);                    /* 574, 586 */
            break;
        }
        case DS_AC:                                                         /* 3844, 3886 */
            if(!dr.kept&&f>=16.f){
                dr.kept=true;
                if(dr.hunt)af_impulse(a,H(a,DR_YAW),5.4f,lever?4.f:0.f,-.48f);  /* 4049, 4050 */
                else af_impulse(a,H(a,DR_YAW),10.f,4.5f,-.44f);                 /* 4047 */
                break;
            }
            /* fall through */
        case DS_ACL:                                                        /* 4052, 3885 */
            if(ground)af_land(a,DS_AL,44,5,-1);
            else if(!down&&(s==DS_ACL||!dr.hunt||f>=10.f))af_go(a,DS_AR,7,3,-1);
            else if(s==DS_AC&&end)af_go(a,DS_ACL,0,10,-1);
            break;
        case DS_AR:                                                         /* 3846, 3872 */
        case DS_ARL:
            if(ground)af_land(a,DS_AL,50,3,10);
            else if(s==DS_AR&&end)af_go(a,DS_ARL,0,10,0);
            break;
        case DS_TC:                                                         /* 3853 */
            if(!dr.kept&&f>=16.f){
                dr.kept=true;
                af_impulse(a,H(a,DR_YAW),11.f,lever?4.f:0.f,-.48f);         /* 4089, 4090 */
                break;
            }
            /* fall through */
        case DS_TCL:                                                        /* 3852 */
            if(ground)af_land(a,DS_TL,0,5,-1);
            else if(!down&&(s==DS_TCL||f>=25.f))af_go(a,DS_TR,0,3,-1);
            else if(s==DS_TC&&end)af_go(a,DS_TCL,0,10,-1);
            break;
        case DS_TR:                                                         /* 3855 */
        case DS_TRL:                                                        /* 3854 */
            if(ground)af_land(a,DS_TL,0,5,16);
            else if(s==DS_TR&&end)af_go(a,DS_TRL,0,0,0);
            break;
        case DS_WC:                                                         /* 4054 */
            if(!dr.kept&&f>=16.f&&down){
                dr.kept=true;
                af_impulse(a,H(a,DR_YAW),10.f,4.5f,-.44f);
                break;
            }
            /* fall through */
        case DS_WCL:                                                        /* 4053 */
            if(ground)af_land(a,DS_WL,s==DS_WC?36:44,s==DS_WC?4:5,-1);
            else if(!down)af_go(a,DS_WR,7,3,-1);
            else if(s==DS_WC&&end)af_go(a,DS_WCL,0,10,-1);
            break;
        case DS_WR:                                                         /* 3877, 3881 */
        case DS_WRL:                                                        /* 3878 */
            if(ground&&s==DS_WR&&f<26.f)af_land(a,DS_WL,50,3,30);
            else if(ground)af_land(a,DS_WE,0,3,-1);
            else if(s==DS_WR&&end)af_go(a,DS_WRL,0,10,0);
            break;
        default:                                                            /* 4019, 4026 */
            if(ground)af_land(a,DS_FL,0,4,-1);
            else if(s==DS_FT&&end)af_go(a,DS_FTL,0,10,0);
            break;
    }
    return true;
}
/* When a follow-up of a landing opens depends on the charge (StartFrameLv2, Lv3). */
static unsigned af_open(const DrEdge *e){
    if(e->cmd==DC_B||dr.level<2)return e->start;
    bool a3=e->cmd==DC_A&&dr.level==3;
    if(dr.state==DS_AL&&dr.hunt&&e->start==70)return a3?55:60;              /* 3845 */
    if(dr.state==DS_TL&&e->start==50)return a3?10:25;                       /* 3851 */
    return e->start;
}

/* X or ZR while GU's own jump or drop is running (4:0 jump, 4:1 drop, 4:14 out of
 * a roll): nodes 547-549, 573-575. Everything else about the jump stays GU's. */
static bool af_take(Word a){
    Word n=H(a,BR_ACTION),held=pad_held(),edge=pad_pressed();
    if(U(a,0)!=base+BR_VT||dr_on||!fl_orig||!af_floor_orig||H(a,BR_GROUP)!=4||B(a,DR_AIR)!=2||
       (n!=0&&n!=1&&n!=14)||(held&(PAD_ZL|PAD_L))||(int16_t)H(a,0x13d6)<=0||af_ground(a)||
       !rise_owns_greatsword()||forge_graphics_isMenuOpen())return false;
    bool drawn=B(a,BR_DRAWN)&1;
    unsigned to=edge&PAD_X?DS_AC:drawn&&(edge&(PAD_ZR|PAD_R))?DS_FT:0;
    if(!to||(!drawn&&n!=1&&F(a,BR_CLOCK)<6.f))return false;
    float v[3],g=F(a,AF_GRAVITY);
    for(unsigned i=0;i<3;i++)v[i]=F(a,AF_VELOCITY+4*i);
    if(!drawn)call(DR_DRAW,a,1,0,0);
    af_begin(a);
    dr_force=to;
    call(DR_REQUEST,a,16,DR_ENTRY,0);
    if(H(a,BR_GROUP)!=16){
        dr_force=0;fly.on=false;B(a,AF_JUMP)=1;
        if(!drawn)call(DR_DRAW,a,0,0,0);
        return false;
    }
    dr.hunt=false;
    af_begin(a);
    for(unsigned i=0;i<3;i++)F(a,AF_VELOCITY+4*i)=v[i];
    fly.applied=F(a,AF_GRAVITY)=g;
    forge_log(1,"[air] attack from GU's jump 4:%u drawn=%u state=%u",n,drawn,to);
    return true;
}
static bool dw_idle(Word a);
static Call af_ledge_next;
static Word af_ledge(Word a,Word b,Word c,Word d){
    if(a&&base&&a==local_actor()&&(af_take(a)||dw_idle(a)))return 0;
    return af_ledge_next?af_ledge_next(a,b,c,d):0;
}
static void af_install(void){
    if(!morph_weapon_entry(AF_FLOOR_FN,0xe92d4df0,0xe28db018)){
        forge_log(2,"[air] floor site mismatch, no aerial moves");
        return;
    }
    forge_hook_create((void*)(uintptr_t)(base+AF_FLOOR_FN),(void*)af_floor,(void**)&af_floor_orig);
    Word slot=base+BR_VT+AF_LEDGE_SLOT;
    static Patch patch;
    if(!af_floor_orig||!slot_take(&patch,slot,AF_LEDGE_ORIG,(void*)af_ledge,&af_ledge_next,"jumps")){
        forge_log(2,"[air] floor hook=%u jump slot=%x, no attacks out of a jump",af_floor_orig!=0,U(slot,0));
        return;
    }
    forge_log(1,"[air] ready jump hook=%u",U(slot,0)==(Word)(uintptr_t)af_ledge);
}
