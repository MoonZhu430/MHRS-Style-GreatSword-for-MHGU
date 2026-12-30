/* R10 wirebugs: gauge, silkbind choice, Power Sheathe buff, HUD, native arts.
 *
 * Three bugs like the other Rise-style mods (refs/.../rise_hammer/silk.inc:
 * resource_step, spend). Costs and recast times are Rise's HunterWire actions:
 * 4018 800, 3861 600, 4207 300, 321 300, 3839 420 frames, one bug each.
 * The silkbinds are driver.inc states; this file never touches motions. */
enum { WB_COUNT=3, WB_ADAMANT=800, WB_SHEATHE=600, WB_STANCE=300, WB_HUNT=420, WB_LEAP=300,
       WB_BUFF=3600, WB_BUFF_RATE=110 /* own values: 60 s, +10% */ };
static struct { Word actor; bool quest; float left[WB_COUNT],max[WB_COUNT],buff; uint8_t fell; } wb;
static unsigned wb_logs;

static bool wb_ready(void){
    for(unsigned i=0;i<WB_COUNT;i++)if(wb.left[i]<=0.f)return true;
    return false;
}
/* built-in Focus: Rise 0.95 / 0.90 / 0.85 of the charge time */
static float wb_focus(void){
    static const float rate[4]={1.f,1.f/.95f,1.f/.90f,1.f/.85f};
    return rate[prefs.focus&3];
}
static void wb_spend(unsigned recast,bool fall){
    for(unsigned i=0;i<WB_COUNT;i++)if(wb.left[i]<=0.f){
        wb.left[i]=wb.max[i]=(float)recast;
        wb.fell=(uint8_t)(fall?wb.fell|1u<<i:wb.fell&~(1u<<i));
        if(wb_logs<200){wb_logs++;forge_log(1,"[wire] bug=%u recast=%u",i,recast);}
        return;
    }
}
static bool wb_in_quest(void){
    Word stage=U(base,0x188ca48);
    return stage&&call(0x3f8634,stage,0,0,0)==1;
}

/* GU puts Hunter Arts on ZL+X and ZL+A. While Rise Style is worn on a quest the
 * equipped arts are hidden from this hunter, as in rise_common/native_arts.inc;
 * nothing in the save or the equipment changes, Guild brings them back. */
typedef Word (*ArtQuery)(Word,unsigned);
typedef void (*ArtBind)(Word);
typedef void (*ArtGain)(Word,int);
static ArtQuery art_id_orig,art_sp_orig;
static ArtBind art_bind_orig;
static ArtGain art_gain_orig;
static Word art_owner,art_record;
static bool arts_ready,arts_tried;
static bool art_mine(Word a){
    return arts_ready&&a&&a==art_owner&&art_record&&U(a,EQUIP_RECORD)==art_record;
}
static Word art_id_hook(Word query,unsigned slot){
    return slot<3&&art_owner&&query==art_record+4?0:art_id_orig(query,slot);
}
static Word art_sp_hook(Word query,unsigned slot){
    return slot<3&&art_owner&&query==art_record+4?0:art_sp_orig(query,slot);
}
static void art_gain_hook(Word a,int points){if(!art_mine(a))art_gain_orig(a,points);}
static void art_wipe(Word a){
    for(unsigned i=0;i<3;i++)if(H(a,0x275e + 2*i)){
        call(0x285fd4,a,0,i,0);
        H(a,0x2758+2*i)=0;H(a,0x275e + 2*i)=0;B(a,0x2768+i)=0;
    }
}
static void art_bind_hook(Word a){
    if(art_mine(a))for(unsigned i=0;i<3;i++){
        call(0x285fd4,a,0,i,0);
        H(a,0x2758+2*i)=0;H(a,0x275e + 2*i)=0;B(a,0x2768+i)=0;
    }
    art_bind_orig(a);
    if(art_mine(a))art_wipe(a);         /* another plugin's own list may have answered */
}
/* The gauge on the right. Its widget looks at the slot only when it is made
 * (0x64cc34: +0xe5 = empty, node +0xc0 hidden), so arts of the gear worn before
 * would stay. +0x1fd of the GUI manager is the slot being set up (world_art_books.inc). */
typedef Word (*ArtHud)(Word,Word,Word,Word);
static ArtHud art_hud_orig;
static unsigned art_hud_hidden;
static Word art_hud_hook(Word ui,Word b,Word c,Word d){
    unsigned slot=ui?U(ui,0x88):3;
    if(slot<3){
        bool mine=art_mine(local_actor()),empty=B(ui,0xe5);
        if(mine&&!empty){
            B(ui,0xe5)=1;
            call(0x56e528,ui,U(ui,0xc0),0,0);
            if(!(art_hud_hidden>>slot&1))forge_log(1,"[wire] art gauge %u hidden",slot);
            art_hud_hidden|=1u<<slot;
        }else if(!mine&&empty&&(art_hud_hidden>>slot&1)){
            Word cell=U(base,0x1838bd8),manager=cell?U(cell,0):0;
            unsigned was=manager?B(manager,0x1fd):0;
            art_hud_hidden&=~(1u<<slot);
            call(0x64cc34,ui,slot,0,0);
            if(!B(ui,0xe5)){B(ui,0xd4)=0xff;call(0x56e528,ui,U(ui,0xc0),1,0);}
            if(manager)B(manager,0x1fd)=(uint8_t)was;
        }
    }
    return art_hud_orig(ui,b,c,d);
}
static void arts_sync(Word a){
    bool want=a&&wb.quest&&!U(a,0x13c8)&&rise_owns_greatsword()&&(int16_t)H(a,0x13d6)>0;
    if(!arts_ready)return;
    if(want){
        Word record=U(a,EQUIP_RECORD);
        if(a==art_owner&&record==art_record){art_wipe(a);return;}
        art_owner=a;art_record=record;
        art_bind_hook(a);
        forge_log(1,"[wire] hunter arts hidden");
    }else if(art_owner){
        /* never touch an actor that is gone */
        bool back=a&&a==art_owner&&U(a,EQUIP_RECORD)==art_record&&U(a,0)==base+BR_VT&&(int16_t)H(a,0x13d6)>0;
        art_owner=art_record=0;
        if(back)art_bind_orig(a);
        forge_log(1,"[wire] hunter arts back=%u",back);
    }
}
static void arts_install(void){
    if(arts_tried||!base)return;
    arts_tried=1;
    static const struct { Word site,first,second; void *hook,**next; } hooks[]={
        {0xe79c8,0xe1a02000,0xe3a00000,(void*)art_id_hook,(void**)&art_id_orig},
        {0xe7a6c,0xe1a02000,0xe3a00000,(void*)art_sp_hook,(void**)&art_sp_orig},
        {0x2878a0,0xe92d4ff0,0xe24dd004,(void*)art_bind_hook,(void**)&art_bind_orig},
        {0x2a2720,0xe92d47f0,0xed2d8b04,(void*)art_gain_hook,(void**)&art_gain_orig}
    };
    bool ok=morph_weapon_entry(0x285fd4,0xe92d4830,0xe0805102);
    for(unsigned i=0;i<4;i++)ok=ok&&morph_weapon_entry(hooks[i].site,hooks[i].first,hooks[i].second);
    if(!ok){forge_log(2,"[wire] arts sites mismatch, native arts stay");return;}
    for(unsigned i=0;i<4;i++){
        forge_hook_create((void*)(uintptr_t)(base+hooks[i].site),hooks[i].hook,hooks[i].next);
        if(!*hooks[i].next){forge_log(2,"[wire] arts hook %x failed",hooks[i].site);return;}
    }
    arts_ready=true;
    if(morph_weapon_entry(0x64cfc0,0xe92d47f0,0xe24dd028))
        forge_hook_create((void*)(uintptr_t)(base+0x64cfc0),(void*)art_hud_hook,(void**)&art_hud_orig);
    if(!art_hud_orig)forge_log(2,"[wire] art gauge site mismatch");
}

/* HUD: the update side fills one of two views, the renderer only reads. */
enum WbGuide { WG_NONE, WG_WEAPON, WG_SILKBIND, WG_FIELD };
typedef struct { float fill[WB_COUNT],buff; bool zl,zh,blue,hints,foot,aim; uint8_t skills,guide; float sight[2]; } WbView;
static bool dw_sight(Word a,float out[2]);
static WbView wb_views[2];
static unsigned wb_front;

static void wb_step(Word a){
    bool quest=wb_in_quest(),on=a&&U(a,0)==base+BR_VT&&rise_owns_greatsword();
    if(a!=wb.actor||quest!=wb.quest){
        wb.actor=a;wb.quest=quest;wb.buff=0.f;
        scroll_use(false);
        for(unsigned i=0;i<WB_COUNT;i++)wb.left[i]=wb.max[i]=0.f;
    }
    arts_sync(a);
    if(!on||forge_graphics_isMenuOpen()){__atomic_store_n(&wb_front,0,__ATOMIC_RELAXED);return;}
    float dt=F(a,0x1c);
    if(!(dt>0.f&&dt<=6.f))dt=0.f;
    for(unsigned i=0;i<WB_COUNT;i++){
        /* Wirebug Whisperer: 2 for bugs spent on a Wirefall, 3 also on the ground */
        float by=dt*(prefs.whisper>=2&&(wb.fell>>i&1)?1.25f:1.f)*(prefs.whisper>=3&&!B(a,0x2505)?1.2f:1.f);
        wb.left[i]=wb.left[i]>by?wb.left[i]-by:0.f;
    }
    if(wb.buff>0.f){
        wb.buff=wb.buff>dt?wb.buff-dt:0.f;
        if(wb.buff<=0.f)forge_log(1,"[wire] sheathe buff over");
    }
    unsigned next=__atomic_load_n(&wb_front,__ATOMIC_RELAXED)==1?2:1;
    WbView *v=&wb_views[next-1];
    bool drawn=B(a,BR_DRAWN)&1,zl=(pad_held()&PAD_ZL)!=0,busy=quest||drawn||wb.buff>0.f;
    for(unsigned i=0;i<WB_COUNT;i++){
        v->fill[i]=wb.left[i]>0.f&&wb.max[i]>0.f?1.f-wb.left[i]/wb.max[i]:1.f;
        if(wb.left[i]>0.f)busy=true;
    }
    v->buff=wb.buff;v->zl=zl;v->zh=!english();v->blue=scroll_blue;v->hints=prefs.hints;
    v->skills=(uint8_t)skills;v->foot=!B(a,0x2505);
    v->guide=!prefs.hints?WG_NONE:drawn?(zl?WG_SILKBIND:WG_WEAPON):zl&&quest?WG_FIELD:WG_NONE;
    v->aim=zl&&quest&&dw_sight(a,v->sight);
    /* fences, not stl/lda: the forms that have already run in the game */
    __atomic_thread_fence(__ATOMIC_RELEASE);
    __atomic_store_n(&wb_front,busy?next:0,__ATOMIC_RELAXED);
}
static void wb_text(void *draw,void *font,float x,float y,float size,Word color,const char *s){
    ImDrawList_AddText_FontPtr(draw,font,size,(BrVec2){x+1.f,y+1.f},0xff101010,s,0,0.f,0);
    ImDrawList_AddText_FontPtr(draw,font,size,(BrVec2){x,y},color,s,0,0.f,0);
}
#include "hud_art.inc"
typedef struct { void *data; uint64_t id; } TextureRef;
extern void *ImTextureData_ImTextureData(void);
extern void ImTextureData_Create(void *,int,int,int);
extern unsigned char *ImTextureData_GetPixels(void *);
extern void ImTextureData_destroy(void *);
extern void igRegisterUserTexture(void *);
extern TextureRef ImTextureData_GetTexRef(void *);
extern void ImDrawList_AddImage(void *,TextureRef,BrVec2,BrVec2,BrVec2,BrVec2,Word);
extern BrVec2 ImFont_CalcTextSizeA(void *,float,float,float,const char *,const char *,const char **);
extern void ImDrawList_AddCircleFilled(void *,BrVec2,float,Word,int);
extern void ImDrawList_AddTriangleFilled(void *,BrVec2,BrVec2,BrVec2,Word);
static void *wb_texture;

/* once, on the render side; as in rise_shared_wire/scroll_hud.inc */
static bool wb_texture_load(void){
    if(wb_texture)return true;
    wb_texture=ImTextureData_ImTextureData();
    if(!wb_texture)return false;
    ImTextureData_Create(wb_texture,0,HUD_W,HUD_H);
    unsigned char *pixels=ImTextureData_GetPixels(wb_texture);
    if(!pixels){
        ImTextureData_destroy(wb_texture);
        wb_texture=0;
        return false;
    }
    for(unsigned i=0;i<sizeof hud_pixels;i++)pixels[i]=hud_pixels[i];
    igRegisterUserTexture(wb_texture);
    forge_log(1,"[wire] hud texture ready");
    return true;
}
/* sine of a turn count 0..1.25 */
static float wb_sine(float turn){
    if(turn>=1.f)turn-=1.f;
    float x=turn<=.25f?turn:turn<.75f?.5f-turn:turn-1.f;
    x*=6.2831853f;
    float y=x*x;
    return x*(1.f+y*(-1.f/6.f+y*(1.f/120.f+y*(-1.f/5040.f+y/362880.f))));
}
static void wb_image(void *draw,TextureRef texture,unsigned art,float cx,float cy,float size,Word color){
    const uint8_t *r=hud_rect[art];
    float w=r[2]*size*.5f,h=r[3]*size*.5f;
    ImDrawList_AddImage(draw,texture,(BrVec2){cx-w,cy-h},(BrVec2){cx+w,cy+h},
        (BrVec2){(float)r[0]/HUD_W,(float)r[1]/HUD_H},
        (BrVec2){(float)(r[0]+r[2])/HUD_W,(float)(r[1]+r[3])/HUD_H},color);
}
/* The guide, after rise_shared_wire/scroll_hud.inc (draw_hint_back,
 * draw_pad_chord, draw_scroll_text). Characters the host font lacks are sprites
 * (draw_scroll_text does it for one), as wide as the font's other characters. */
static unsigned wb_han(const char *s){
    static const char *const lacks[]={"翔","呵","狩"};
    for(unsigned i=0;i<3;i++)if(s[0]==lacks[i][0]&&s[1]==lacks[i][1]&&s[2]==lacks[i][2])return HA_HAN0+i;
    return 0;
}
/* draws when draw is set; returns the width either way */
static float wb_line(void *draw,void *font,TextureRef texture,float x,float y,float size,Word color,const char *s){
    float from=x;
    while(*s){
        const char *end=s;
        unsigned art=0;
        while(*end&&!(art=wb_han(end)))end++;
        if(end!=s){
            if(draw)ImDrawList_AddText_FontPtr(draw,font,size,(BrVec2){x,y},color,s,end,0.f,0);
            x+=ImFont_CalcTextSizeA(font,size,4096.f,0.f,s,end,0).x;
        }
        if(art){
            float w=ImFont_CalcTextSizeA(font,size,4096.f,0.f,"飞",0,0).x;
            if(draw)wb_image(draw,texture,art,x+w*.5f,y+size*.5f,w/22.f,color);
            x+=w;end+=3;
        }
        s=end;
    }
    return x-from;
}
static void wb_plate(void *draw,float cx,float cy,float w,float h,float s){
    ImDrawList_AddRectFilled(draw,(BrVec2){cx-w*.5f-9.f*s,cy-h*.5f-4.f*s},
        (BrVec2){cx+w*.5f+9.f*s,cy+h*.5f+4.f*s},0xb0212121,4.f*s,0);
}
static void wb_label(void *draw,void *font,TextureRef texture,float cx,float cy,float size,float room,float s,Word color,const char *text){
    float w=wb_line(0,font,texture,0.f,0.f,size,0,text);
    if(w>room){size*=room/w;w=room;}
    wb_plate(draw,cx,cy,w,size,s);
    wb_line(draw,font,texture,cx-w*.5f+1.f,cy-size*.5f+1.f,size,0xff101010,text);
    wb_line(draw,font,texture,cx-w*.5f,cy-size*.5f,size,color,text);
}
enum { WK_X=1, WK_A=2, WK_ZL=4 };
static void wb_keys(void *draw,void *font,TextureRef texture,float cx,float cy,float size,float s,Word color,unsigned keys){
    unsigned count=0;
    for(unsigned i=0;i<3;i++)count+=keys>>i&1;
    float gap=size*.56f,w=(float)count*size+(float)(count-1)*gap,x=cx-w*.5f;
    wb_plate(draw,cx,cy,w,size,s);
    for(unsigned i=0;i<3;i++){
        if(!(keys>>i&1))continue;
        wb_image(draw,texture,HA_X+i,x+size*.5f,cy,size/32.f,color);
        if(--count)ImDrawList_AddText_FontPtr(draw,font,size*.8f,(BrVec2){x+size+size*.06f,cy-size*.4f},color,"+",0,0.f,0);
        x+=size+gap;
    }
}
/* columns: middle, left, right; measured from the long sword mod's picture */
static void wb_guide(void *draw,void *font,TextureRef texture,const WbView *v,float x,float y,float s){
    static const float at[3][3]={{0.f,-148.f,-90.f},{-295.f,-25.f,33.f},{295.f,-25.f,33.f}};
    static const uint8_t rows[3]={2,0,1},keys[3]={WK_X,WK_X|WK_A,WK_A};
    static const char *const commands[3][2]={{"X / A / X+A","X / A / X+A"},{"蓄力中 A","Charging: A"},{"强蓄力后 推杆+X","After strong: Stick+X"}};
    static const char *const swap[2]={"Switch Skill Swap","迅速切换"},
        *const field[3][2]={{"Wiredash (Up)","疾翔（上方）"},{0,0},{"Wiredash (Forward)","疾翔（前方）"}};
    bool bug=false,weapon=v->guide==WG_WEAPON;
    for(unsigned i=0;i<WB_COUNT;i++)bug=bug||v->fill[i]>=1.f;
    for(unsigned i=0;i<3;i++){
        const char *name=weapon?skill_name(rows[i],skill_pick(v->skills,rows[i])):i==1?swap[v->zh]:
            v->guide==WG_FIELD?field[i][v->zh]:skill_name(i?4:3,skill_pick(v->skills,i?4:3));
        bool ready=weapon||(i==1?v->foot:bug&&(v->foot||v->guide==WG_FIELD));
        Word color=ready?0xffffffff:0xffa0a0a0;
        float cx=x+at[i][0]*s,cy=y+at[i][1]*s;
        if(weapon)wb_label(draw,font,texture,cx,cy,21.f*s,275.f*s,s,color,commands[i][!v->zh]);
        else wb_keys(draw,font,texture,cx,cy,32.f*s,s,color,keys[i]);
        wb_label(draw,font,texture,cx,y+at[i][2]*s,27.f*s,275.f*s,s,color,name);
    }
}
static void wb_render(void){
    unsigned front=__atomic_load_n(&wb_front,__ATOMIC_RELAXED);
    __atomic_thread_fence(__ATOMIC_ACQUIRE);
    if(!base||!front||forge_graphics_isMenuOpen())return;
    const WbView *v=&wb_views[front-1];
    const BrViewport *view=igGetMainViewport();
    void *draw=igGetForegroundDrawList_Nil(),*font=igGetFont();
    if(!view||!draw||!font||view->size.y<100.f)return;
    /* hud_HunterWire: items 60 px apart around the middle; 32 px below Rise's
     * place, like the reference, so that the scroll fits above them */
    float s=view->size.y/1080.f,x=view->pos.x+view->size.x*.5f,y=view->pos.y+1046.f*s,book=y-81.f*s;
    if(!wb_texture_load())return;
    TextureRef texture=ImTextureData_GetTexRef(wb_texture);
    for(unsigned i=0;i<WB_COUNT;i++){
        float cx=x+((float)i-1.f)*60.f*s,fill=v->fill[i];
        if(fill>=1.f){
            wb_image(draw,texture,HA_BUG,cx,y-4.f*s,s,0xffffffff);
            continue;
        }
        /* recharging: dark disc, the gauge sweeping round, the ring on top */
        ImDrawList_AddCircleFilled(draw,(BrVec2){cx,y},13.f*s,0x9a000000,24);
        BrVec2 prev={cx,y-12.5f*s};
        for(unsigned j=1;j<=24;j++){
            float turn=fill*(float)j/24.f;
            BrVec2 next={cx+wb_sine(turn)*12.5f*s,y-wb_sine(turn+.25f)*12.5f*s};
            if(fill>.01f)ImDrawList_AddTriangleFilled(draw,(BrVec2){cx,y},prev,next,0xffb8f3b9);
            prev=next;
        }
        wb_image(draw,texture,HA_COVER,cx,y,s,0xffffffff);
    }
    /* pnl_WireAiming, drawn where the ZL+ZR dash would go */
    if(v->aim)wb_image(draw,texture,HA_AIM,x+v->sight[0]*view->size.y,
        view->pos.y+view->size.y*(.5f+v->sight[1]),s,0xffffffff);
    wb_image(draw,texture,HA_DIAMOND,x,book,s,0xffffffff);
    wb_image(draw,texture,v->blue?HA_BLUE:HA_RED,x,book,s,0xffffffff);
    if(v->hints){
        if(v->zl)wb_keys(draw,font,texture,x,book+38.f*s,18.f*s,s,0xffffffff,WK_X|WK_A);
        else wb_keys(draw,font,texture,x-51.f*s,book,18.f*s,s,0xffffffff,WK_ZL);
        if(v->guide)wb_guide(draw,font,texture,v,x,book,s);
    }
    float size=24.f*s;
    if(v->buff>0.f){
        unsigned sec=(unsigned)(v->buff/60.f)+1;
        char t[48],*p=br_num(br_put(t,v->zh?"强化纳刀 ":"Power Sheathe "),sec);
        *p=0;
        wb_text(draw,font,x+100.f*s,y-12.f*s,size,0xff73d4ff,t);
    }
}
