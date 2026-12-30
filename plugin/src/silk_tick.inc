static void si_show(unsigned from,unsigned to,Word a,bool on,float step){
    for(unsigned k=from;k<to;k++)if(on)si_keep(k,a,step);else si_clear(k,a);
}
/* while the silk pulls the hunter along */
static bool si_pulled(Word a){
    /* where the root tracks are fast */
    static const struct { uint8_t state,from,to; } runs[]={
        {DS_SH_F,40,68},{DS_SH_L,40,68},{DS_SH_R,40,68},{DS_SH_B,40,70},{DS_AD,30,78},{DS_BK,12,42},
        {DS_BK_S,12,42},{DS_BK_T,12,42},{DS_BK_G,12,42}};
    if(!dr_on||a!=dr.owner)return false;
    if(dw_is(dr.state))return dw.pulling;
    float f=F(a,BR_CLOCK);
    for(unsigned i=0;i<sizeof runs/sizeof *runs;i++)
        if(runs[i].state==dr.state)return f>=(float)runs[i].from&&f<(float)runs[i].to;
    return dr.state==DS_HE_J&&f<45.f;
}
static void si_trail(Word a,bool on,float step){
    static bool was;
    bool now=on&&si_pulled(a);
    if(now){
        for(unsigned n=was?SI_POINTS-1u:0;n;n--)for(unsigned i=0;i<3;i++)si_past[n][i]=si_past[n-1][i];
        for(unsigned n=0;n<(was?1u:SI_POINTS);n++)
            for(unsigned i=0;i<3;i++)si_past[n][i]=F(a,BR_POS_X+4*i)+(i==1?95.f:0.f);
    }
    was=now;
    si_show(SI_TRAIL,SI_LINES,a,now,step);
}
/* which silk lines are up this update; needs the driver's state and wb.buff */
static void si_step(Word a){
    if(!a||U(a,0)!=base+BR_VT){for(unsigned k=0;k<SI_LINES;k++)si_lines[k].actor=0;return;}
    bool on=rise_owns_greatsword()&&!forge_graphics_isMenuOpen()&&si_ready();
    float step=F(a,0x1c);
    if(!(step>0.f&&step<=6.f))step=0.f;
    si_show(SI_BAND,SI_BLADE,a,on&&wb.buff>0.f,step);
    /* EnableBlocking to FinishBlockingEffect; the first frames of a block (4199) keep it */
    si_show(SI_BLADE,SI_RING,a,on&&dr_on&&a==dr.owner&&
        (dr_stance(dr.state)||(dr.state==DS_ST_OK&&F(a,BR_CLOCK)<20.f)||
         dr.state==DS_AD||dr.state==DS_AD_C||dr.state==DS_AD_L),step);
    /* GreatSwordDrawWireTameHyperArmorEffect sits on the rush and on the charge after it
     * (4012/4018, 4014, 4040). Its element is not in the data; 500 is the only
     * lasting light of the great sword (200, 300 are flashes) */
    si_show(SI_RING,SI_TRAIL,a,on&&dr_on&&a==dr.owner&&dr.state==DS_ST_OK&&F(a,BR_CLOCK)<(float)SI_BURST,step);
    si_trail(a,on,step);
    const SiCast *cast=0;
    float f=F(a,BR_CLOCK);
    if(on&&dr_on&&a==dr.owner){
        unsigned mot=dr_states[dr.state].mot;
        for(unsigned i=0;i<sizeof si_casts/sizeof *si_casts;i++)
            if(si_casts[i].mot==mot&&f>=(float)si_casts[i].start&&f<(float)si_casts[i].end)cast=&si_casts[i];
    }
    si_hand=SI_HAND;
    bool dash=on&&dr_on&&a==dr.owner&&dw_thread(a,&si_hand,si_end);
    si_show(SI_THREAD,SI_BAND,a,cast!=0||dash,step);
    if(!cast)return;
    float t=(f-(float)cast->start)/(float)cast->move;
    if(t>1.f)t=1.f;
    float x=cast->from[0]+(cast->to[0]-cast->from[0])*t,y=cast->from[1]+(cast->to[1]-cast->from[1])*t,
          z=cast->from[2]+(cast->to[2]-cast->from[2])*t,turn=(float)H(a,DR_YAW)/65536.f;
    float s=wb_sine(turn),c=wb_sine(turn+.25f);
    si_end[0]=F(a,BR_POS_X)+x*c+z*s;
    si_end[1]=F(a,BR_POS_X+4)+y;
    si_end[2]=F(a,BR_POS_X+8)-x*s+z*c;
}
