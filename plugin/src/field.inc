/* Field layer. Idle, walk, draw and sheathe are GU's own clips again (R10.4, asked
 * for by the user; Rise's idle and draw are the same clips within 1-9 degrees), so
 * sword, sound and handling stay together. The drawn front roll keeps Rise's clip.
 *
 * Attacks: GU's handlers wait for fixed frames of their own clips (R4.2a
 * dead-lock), so driver.inc runs them instead. */
static PlayMotion fl_orig;
static Patch fl_patch;
static unsigned fl_all_logs, fl_tried, fl_bad_slot;
static Word fl_last_m, fl_last_g, fl_last_a;
/* Rise motion on screen under a motion id of GU's own, for grip.inc */
static Word fl_mot, fl_id;

/* R8: most of Rise's clips are GU's own animations again (tools/r8/same.py:
 * same length, 1-3 degrees). Those play under GU's motion number, so that GU's
 * sound sheet and effect list (both keyed by that number) run by themselves.
 * The engine looks the clip up by number on every tick (0x951680), so the
 * pointer in the motion table is exchanged for as long as the motion shows and
 * put back afterwards. One exchange at a time: there is one base layer. */
enum { SW_COM=0xf04, SW_FRAMES=8, SW_EVENTS=0x34, SW_ROLL=275 };
static struct { Word owner,field,bank,slot,native,clip,id; } sw;

static Word sw_bank(Word a,Word field){
    Word res=U(a,field);
    return res?U(res,BR_BANK):0;
}
static void sw_restore(Word a){
    if(!sw.bank)return;
    Word bank=a?sw_bank(a,sw.field):0;
    if(!bank)return;                    /* no hunter: ask again later */
    /* another table means that the old one is gone */
    if(bank==sw.bank&&U(bank,8+4*sw.slot)==sw.clip)U(bank,8+4*sw.slot)=sw.native;
    sw.bank=0;
}
/* events: also use GU's event track, for motions that GU's own handler runs */
static bool sw_put(Word a,Word field,Word slot,Word clip,bool events){
    sw_restore(a);
    Word bank=sw_bank(a,field);
    if(!bank||!clip||sw.bank||H(bank,6)<=slot)return false;
    Word native=U(bank,8+4*slot);
    if(!native||native==clip)return false;
    if(events){
        /* the front roll is cut to GU's length: control comes back as before */
        if(slot==28&&U(native,SW_FRAMES)==59&&U(clip,SW_FRAMES)==94)U(clip,SW_FRAMES)=59;
        U(clip,SW_EVENTS)=U(native,SW_EVENTS);
    }
    if(U(native,SW_FRAMES)!=U(clip,SW_FRAMES))return false;
    sw.owner=a;sw.field=field;sw.bank=bank;sw.slot=slot;sw.native=native;sw.clip=clip;
    sw.id=(field==SW_COM?0:0x500)+slot;
    U(bank,8+4*slot)=clip;
    return true;
}
/* put it back as soon as the motion is gone, whoever took the hunter over */
static void sw_poll(Word a){
    if(!sw.bank||!a)return;
    if(a==sw.owner&&U(a,0)==base+BR_VT&&H(a,BR_MOTION)==sw.id&&rise_owns_greatsword())return;
    sw_restore(a);
}
/* Drawn front roll: GU's handler, number and sounds, Rise's clip. */
static void fl_locomotion(Word a,Word g,Word act,Word motion){
    if(!(B(a,BR_DRAWN)&1)||B(a,0x2505)||motion!=28u||g!=1||(act!=6&&act!=27))return;
    const unsigned mot=10,slot=SW_ROLL;
    Word bank=sw_bank(a,BR_BANK_RES),clip=bank&&H(bank,6)>slot?U(bank,8+4*slot):0;
    if(!sw_put(a,SW_COM,28,clip,true)){
        if(fl_bad_slot<12){fl_bad_slot++;forge_log(2,"[field] no swap mot=%u clip=%x",mot,clip);}
        return;
    }
    fl_mot=mot;fl_id=sw.id;
}

static Word __attribute__((pcs("aapcs-vfp"))) fl_play(Word a,Word layer,Word motion,
        Word flags,float blend,float start,float rate){
    if(base&&a&&layer==0&&a==local_actor()){sw_restore(a);fl_mot=0;}
    if(fl_orig&&base&&a&&layer==0&&
       a==local_actor()&&rise_owns_greatsword()&&!forge_graphics_isMenuOpen()){
        if(dr_enter&&motion>=5000u&&motion<5320u&&H(a,BR_GROUP)==16&&dr_enter_bind(a))return 0;
        Word gq=H(a,BR_GROUP),aq=H(a,BR_ACTION);
        if((motion!=fl_last_m||gq!=fl_last_g||aq!=fl_last_a)&&fl_all_logs<400){
            fl_all_logs++;fl_last_m=motion;fl_last_g=gq;fl_last_a=aq;
            forge_log(1,"[field] req mot=%u flags=%x blend=%u start=%u g=%u act=%u drawn=%u mv=%x held=%x clk=%u",
                motion,flags,(unsigned)(blend*10.f),(unsigned)start,gq,aq,B(a,BR_DRAWN)&1,
                H(a,BR_MOTION),pad_held(),(unsigned)(F(a,BR_CLOCK)*100.f));
        }
        fl_locomotion(a,gq,aq,motion);
    }
    return fl_orig?fl_orig(a,layer,motion,flags,blend,start,rate):0;
}

static void fl_install(void){
    if(fl_tried||!base)return;
    fl_tried=1;
    Word vt=base+BR_VT;
    Call next=0;
    if(!slot_take(&fl_patch,vt+0xc4,0x2a1d8c,(void*)fl_play,&next,"motions"))return;
    fl_orig=(PlayMotion)(uintptr_t)next;
    forge_log(1,"[field] bind vt patch ready slot=%x orig=%x",vt+0xc4,(Word)(uintptr_t)next);
}
