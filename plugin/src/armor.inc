/* R7.1 armor and damage reduction, included by driver.inc.
 *
 * Rise values (GreatSword.motfsm2, node numbers), all from the node's entry:
 *   3916/3920 tackle          HyperArmorSetTimer 40, DamageReduce 40 at 50%
 *   3921 lead-in to it        DamageReduce 18 at 50%
 *   3927 wide slash (chained) SuperArmorSetTimer 110
 *   3925 rising slash (chained) SuperArmorSetTimer 210
 * The normal charge nodes and their parents carry no armor timer.
 *
 * Armor is GU's own: 0x2830 is the super armor timer (great sword handlers
 * write 140 to it, 0x1161258), 0x2838 the strong one; 0x2f4ee0 and 0x2f147c
 * test them and 0x29cf40 counts them down. They are refreshed while the Rise
 * window is open, so they end by themselves with the move.
 * GU's strong armor does not cover every knock-back kind; those, and the
 * halved damage, follow the hammer (refs/.../rise_hammer/armor.inc:1-59). */
enum {
    AR_SUPER=0x2830, AR_HYPER=0x2838,
    AR_DISPATCH=0x2ee508, AR_HP=0x2f0c9c, AR_KIND=0x2f147c,
    AR_PENDING=0x31e0, AR_HIT_KIND=0x3216, AR_HIT_DAMAGE=0x321c, AR_LIFE=0x13d6
};
enum { ARF_SUPER=1, ARF_HYPER=2, ARF_REDUCE=4, ARF_GUARD=8, ARF_PARRY=16 };
/* R9: percent of the damage that gets through. Guard tackle: own value, Rise
 * runs its guard formula there. Rage slash: DamageReduce 50 in the lead-ins
 * (3996-3999), 30 in the hold (3994). */
enum { AR_GUARD_KEEP=20 };
static unsigned ar_keep;
static Call ar_native,ar_native_hp,ar_native_kind;
static Word ar_actor,ar_debit;
static unsigned ar_tried,ar_logs;

static unsigned ar_flags(Word a){
    if(!dr_on||!a||a!=dr.owner||dr.leave||H(a,BR_GROUP)!=16)return 0;
    float t=F(a,BR_CLOCK)-(float)dr.start;
    switch(dr.state){
        case DS_TACKLE1:case DS_TACKLE2:return t<=40.f?ARF_HYPER|ARF_REDUCE:0;
        case DS_TO_TACKLE:return t<=18.f?ARF_REDUCE:0;
        case DS_WIDEK:return t<=110.f?ARF_SUPER:0;
        case DS_RISEK:return t<=210.f?ARF_SUPER:0;
        /* guard tag 0x3d8adb85 to frame 120, super armor tag on the whole move */
        case DS_GT1:case DS_GT2:case DS_GT_ROLL:case DS_GT_WIDE:
            return F(a,BR_CLOCK)<=(float)DR_GUARD_TO?ARF_HYPER|ARF_REDUCE|ARF_GUARD:ARF_SUPER;
        case DS_RG_BACK:case DS_RG:return ARF_SUPER;
        case DS_SW3:case DS_SW3N:return ARF_HYPER;
        case DS_AD:case DS_AD_C:case DS_AD_L:return ARF_HYPER|ARF_REDUCE;          /* 4018, 4014, 4041 */
        case DS_ST_OK:return t<=40.f?ARF_HYPER|ARF_REDUCE:ARF_HYPER;               /* 4199 */
        case DS_AD_OUT:case DS_SH_F:case DS_SH_L:case DS_SH_R:case DS_SH_B:return ARF_SUPER;
        case DS_BK:case DS_BK_S:case DS_BK_T:return t>=45.f&&t<=80.f?ARF_HYPER:ARF_SUPER; /* 4226-4231 */
        default:break;
    }
    if(dr_stance(dr.state))return ARF_PARRY|ARF_SUPER;
    if(dr_raging(dr.state))return ARF_HYPER|ARF_REDUCE;
    return dr.state>=DS_V1D&&dr.state<=DS_RS3?ARF_SUPER:0;
}
static unsigned ar_percent(void){
    return dr_guarding(dr.state)?AR_GUARD_KEEP:dr.state==DS_ST_OK?30:dr.state==DS_RG_L||dr.state==DS_RG_L2?70:50;
}
static void ar_tick(Word a){
    unsigned f=ar_flags(a);
    if(f&ARF_SUPER&&F(a,AR_SUPER)<2.f)F(a,AR_SUPER)=2.f;
    if(f&ARF_HYPER&&F(a,AR_HYPER)<2.f)F(a,AR_HYPER)=2.f;
}

/* damage of the hit being processed: cut once, never below 1 */
static Word ar_hp(Word a,Word value,Word c,Word d){
    if(a&&a==ar_debit&&(int)value<0&&(d==1||d==2)){
        ar_debit=0;
        int left=(int)value*(int)ar_keep/100;
        value=left?(Word)left:(Word)-1;
    }
    return ar_native_hp(a,value,c,d);
}
static Word ar_kind(Word a,Word kind,Word c,Word d){
    if(a&&a==ar_actor)switch(kind){
        case 2:case 3:case 4:case 5:case 6:case 7:case 10:case 13:case 18:case 19:case 30:case 31:case 49:return 1;
    }
    return ar_native_kind(a,kind,c,d);
}
static Word ar_dispatch(Word a,Word b,Word c,Word d){
    if(!a||!dr_on||a!=dr.owner||!B(a,AR_PENDING)||(int16_t)H(a,AR_HIT_DAMAGE)<0||(int16_t)H(a,AR_LIFE)<=0)
        return ar_native(a,b,c,d);
    unsigned kind=B(a,AR_HIT_KIND),flags=ar_flags(a),damage=H(a,AR_HIT_DAMAGE),hp=H(a,AR_LIFE);
    unsigned state=dr.state,f=(unsigned)F(a,BR_CLOCK);
    /* grabs and scripted hits keep their native course (hammer's list) */
    if((kind>=25&&kind<=29)||kind==58||kind==67||kind==68||kind==70)flags=0;
    if((flags&ARF_PARRY)&&!dr.parried){
        /* taken whole by the stance; the hammer's Water Strike drops the hit the
         * same way (mechanics.inc, water_damage). Rise's 100 degree front arc is
         * not checked. */
        dr.parried=true;
        B(a,AR_PENDING)=0;
        flags=0;
        forge_log(1,"[wire] stance blocked state=%u f=%u kind=%u dmg=%u",state,f,kind,damage);
    }else if(flags&ARF_PARRY)B(a,AR_PENDING)=0;
    Word actor=ar_actor,debit=ar_debit;
    ar_actor=flags&ARF_HYPER?a:0;
    ar_debit=flags&ARF_REDUCE?a:0;
    ar_keep=ar_percent();
    if((flags&ARF_GUARD)&&!dr.guarded){
        dr.guarded=true;
        forge_log(1,"[gs] guard=1 state=%u f=%u",state,f);
    }
    Word res=ar_native(a,b,c,d);
    ar_actor=actor;ar_debit=debit;
    if(dr_raging(state)&&H(a,AR_LIFE)<hp)dr.rage+=hp-H(a,AR_LIFE);
    if(ar_logs<300){
        ar_logs++;
        forge_log(1,"[gs] struck state=%u f=%u armor=%u kind=%u dmg=%u hp=%u->%u then g=%u act=%u",
            state,f,flags,kind,damage,hp,H(a,AR_LIFE),H(a,BR_GROUP),H(a,BR_ACTION));
    }
    return res;
}

static void ar_install(void){
    static const struct { Word at,first,second; Call fn; Call *saved; } hooks[]={
        {AR_HP,0xe92d47f0,0xe1a07002,ar_hp,&ar_native_hp},
        {AR_KIND,0xe92d4070,0xe1a06001,ar_kind,&ar_native_kind},
        {AR_DISPATCH,0xe92d4ff0,0xe28db01c,ar_dispatch,&ar_native}
    };
    if(ar_tried||!base)return;
    ar_tried=1;
    for(unsigned i=0;i<3;i++){
        Word w0=U(base,hooks[i].at),w1=U(base,hooks[i].at+4);
        if(!((w0==hooks[i].first&&w1==hooks[i].second)||(w0==0xe51ff004&&w1&&!(w1&3)))){
            forge_log(2,"[gs] armor site %x mismatch %x %x, damage stays native",hooks[i].at,w0,w1);
            return;
        }
    }
    /* the dispatch hook goes last: without it the other two pass through */
    for(unsigned i=0;i<3;i++){
        forge_hook_create((void*)(uintptr_t)(base+hooks[i].at),(void*)hooks[i].fn,(void**)hooks[i].saved);
        if(!*hooks[i].saved){forge_log(2,"[gs] armor hook %x failed",hooks[i].at);return;}
    }
    forge_log(1,"[gs] armor ready");
}
