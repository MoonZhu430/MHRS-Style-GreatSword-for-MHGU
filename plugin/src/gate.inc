/* R4.2 request log on the great sword's vtable slot vt+0x2f8
 * (base+0x1160650, the weapon's allow-step function).
 *
 * R4.5: attack requests are never blocked; those that start a Rise move are
 * asked for as 16:19 (dr_reroute in driver.inc).
 *
 * R4.2a never intercepts a request. Every R4.1 build that blocked requests
 * here lost the takeover or left a half-built native action (R4.1d crash),
 * and the Longsword reference lets the native state machine run. The slot
 * stays hooked only so each test log shows which (group, action) GU asked
 * for from which state; that is how the group-16 skin table in field.inc is
 * checked against real play.
 *
 * Logging is deduplicated on (g, n, current group, current action) so the
 * quota is not spent on the same request repeated every frame. */
static unsigned dr_force;       /* state the plugin has asked for, driver.inc */
static Call ga_orig;
static Patch ga_patch;
static unsigned ga_logs, ga_tried;
static Word ga_last_key;
static Word ga_from; /* group the last group-16 request came from */

static Word ga_allow(Word a,Word g,Word n,Word p){
    if(ga_orig&&a&&base&&a==local_actor()&&U(a,0)==base+BR_VT&&
       rise_owns_greatsword()&&!forge_graphics_isMenuOpen()){
        Word gnow=H(a,BR_GROUP),anow=H(a,BR_ACTION);
        if(g==16)ga_from=gnow;
        Word key=(g<<16)^(n<<8)^(gnow<<4)^anow;
        if(key!=ga_last_key&&ga_logs<300){
            ga_last_key=key;
            ga_logs++;
            forge_log(1,"[gate] call g=%u n=%u p=%x gnow=%u anow=%u drawn=%u held=%x press=%x",
                g,n,p,gnow,anow,B(a,BR_DRAWN)&1,pad_held(),pad_pressed());
        }
    }
    /* ZL chord with the sword on the back: the wirebugs, GU may not draw (hammer.c:848) */
    if((g==16||g==32||(g==1&&n==1))&&a&&base&&a==local_actor()&&!dr_force&&dw_owns(a))return 0;
    if(g==16&&ga_orig&&a&&base&&a==local_actor()&&U(a,0)==base+BR_VT){
        n=dr_reroute(a,n,p);
        Word res=ga_orig(a,g,n,p);
        dr_rerouted(a);
        return res;
    }
    return ga_orig?ga_orig(a,g,n,p):0;
}

static void ga_install(void){
    if(ga_tried||!base)return;
    ga_tried=1;
    Word vt=base+BR_VT;
    if(!slot_take(&ga_patch,vt+0x2f8,0x1160650,(void*)ga_allow,&ga_orig,"requests"))return;
    forge_log(1,"[gate] request log ready slot=%x orig=%x",vt+0x2f8,(Word)(uintptr_t)ga_orig);
}
