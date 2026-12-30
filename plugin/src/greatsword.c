#include <stdint.h>
#include <stdbool.h>
typedef uint32_t Word;
typedef struct { uint16_t major,minor,patch; char name[64]; } PluginInitParam;
#include "forge.h"
#define U(a,o) FIELD(Word,a,o)
#define H(a,o) FIELD(uint16_t,a,o)
#define B(a,o) FIELD(uint8_t,a,o)
#define F(a,o) FIELD(float,a,o)
static Word base;
static Word call(Word off,Word a,Word b,Word c,Word d){
    return ((Call)(uintptr_t)(base+off))(a,b,c,d);
}
#include "input.inc"
#include "style.inc"
/* motion the driver has bound right now (driver.inc), read by grip.inc */
static bool dr_on;
static Word dr_mot, dr_phys;
/* Rise state the running native phase-0 attack tick must show (driver.inc),
 * read by field.inc's bind hook so that GU's own clip never reaches the screen */
static Word dr_enter;
static Word dr_enter_bind(Word a);
static bool dr_roll(Word a);
static bool dr_wire_idle(Word a);
static bool dw_idle(Word a);
static bool dw_owns(Word a);
static Word dr_reroute(Word a,Word n,Word p);
static void dr_rerouted(Word a);
#include "ground.inc"
#include "field.inc"
#include "gate.inc"
#include "grip.inc"
#include "hits.inc"
#include "feel.inc"
#include "wire.inc"
#include "silk.inc"
#include "driver.inc"
EXPORT void forge_onLoad(PluginInitParam *p){
    const char *s="Rise Great Sword";
    unsigned i;
    p->major=2;p->minor=p->patch=0;
    for(i=0;i<sizeof p->name;i++)if(!(p->name[i]=s[i]))break;
}
EXPORT void forge_onInit(void){
    base=forge_mem_getMainTextAddr();
    forge_log(1,"[greatsword] plugin loaded base=%x",base);
}
EXPORT void forge_onUpdate(float dt){
    (void)dt;
    if(!base)return;
    install_style_entry();
    poll_style();
    poll_input();
    br_install();
    fl_install();
    ga_install();
    grip_install();
    dr_install();
    ar_install();
    arts_install();
    si_install();
    dr_poll();
}
EXPORT void forge_onImGuiRender(void){}
EXPORT void forge_onImGuiFreeRender(void){wb_render();}
