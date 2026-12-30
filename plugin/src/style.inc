/* B2 equipment-box style menu. Adds a seventh "崛起风格" row for Great
 * Sword only. Default stays off, so Guild and the other native styles
 * remain. Rise Style stores Guild in the GU slot and lets the plugin
 * own the weapon. Books and Rise motions are later tasks. */
enum {
    PLAYER_MANAGER=0x1885b58, LOCAL_ACTOR=0x2772c4, PLAYER_RECORD=0x275a30,
    EQUIP_RECORD=0x13c4, WEAPON_KIND=1236, NATIVE_STYLE=1241,
    GS_KIND=0, MENU_PAD=0x188c670, MENU_PRESSED=0x6bfc,
    STOCK_STYLES=6, EXTRA_STYLE_NODE=0x4e, GUILD_NODE=7,
    SAVE_MAGIC=0x31534752, SAVE_MAGIC2=0x32534752
};
static const struct { Word address,first,second; } style_sites[]={
    {0x6394b8,0xe92d48f0,0xe24dd008},
    {0x5490fc,0xe92d4ff0,0xe24dd004},
    {0x548b7c,0xe92d4ff0,0xe24dd014}
};
static const struct { Word address,second; } status_sites[]={
    {0x62fb78,0xe24dd004},
    {0x633450,0xe24dd014}
};
static Call native_description,style_native_tick,native_open;
static Call native_status_large,native_status_small;
static bool style_ready,rise_on,pending_choice,prefs_loaded;
/* Switch skills, one bit each in the save file; 0 = the standard move, which is
 * also what older files hold. `skills` is the scroll in use. */
enum { SK_GUARD=1, SK_RAGE=2, SK_SURGE=4, SK_STANCE=8, SK_LEAP=16, SK_HUNT=32, SK_ROWS=5 };
static unsigned skills;
/* R12: choices of both scrolls and the setup page; the whole save file */
typedef struct { Word magic; uint8_t rise,book[2],focus,whisper,hints,end[2]; } GsPrefs;
_Static_assert(sizeof(GsPrefs)==12,"save file");
static GsPrefs prefs={SAVE_MAGIC2,0,{0,0},0,0,1,{0,0}};
static bool scroll_blue;                /* the scroll in use */
static void scroll_use(bool blue){scroll_blue=blue;skills=prefs.book[blue];}
/* Row 3 (ZL+X) has three moves, the others two. */
static unsigned skill_pick(unsigned mask,unsigned row){
    return row==3?(mask&SK_STANCE?1:mask&SK_HUNT?2:0):mask>>row&1;
}
static unsigned skill_with(unsigned mask,unsigned row,unsigned pick){
    if(row!=3)return (mask&~(1u<<row))|pick<<row;
    return (mask&~(unsigned)(SK_STANCE|SK_HUNT))|(pick==1?SK_STANCE:pick==2?SK_HUNT:0);
}
static Word style_box;
static unsigned rise_row;
/* The list has eight widgets. With other mods' styles in all of them ours takes
 * the place of Alchemy (row 4 of the table at 0x162c5a0: 0 1 2 3 5 4, style 5). */
enum { LIST_ROWS=8, ALCHEMY_ROW=4, ALCHEMY_NODE=0x46 };
static unsigned rise_rows;              /* rows in the list, ours included */
static bool rise_swap,rise_pages;       /* in Alchemy's place; the list has page keys */
static const char *style_name_zh="崛起风格";
static const char *style_name_en="Rise Style";

static bool morph_weapon_entry(Word addr,Word first,Word second){
    Word a=U(base,addr),b=U(base,addr+4);
    return (a==first&&b==second)||(a==0xe51ff004&&b&&!(b&3));
}
/* One entry of the great sword's function table. Another mod may have put its own
 * function there first: ours then goes in front and passes on to it, so that both
 * work. slot_watch reports an entry that somebody replaces after us. */
enum { SLOT_MAX=8 };
static struct { Word slot,ours; const char *name; bool told; } slots[SLOT_MAX];
static unsigned slot_count;
static bool slot_take(Patch *patch,Word slot,Word stock,void *ours,Call *next,const char *name){
    Word cur=U(slot,0);
    if(!cur||(cur&3)){forge_log(2,"[compat] %s: entry holds %x, not taken",name,cur);return false;}
    if(cur!=base+stock)forge_log(1,"[compat] %s: shared with another mod at %x",name,cur);
    *next=(Call)(uintptr_t)cur;
    *patch=forge_patch_create((void*)(uintptr_t)slot,&ours,4,0);
    if(patch->address)forge_patch_enable(patch);
    if(U(slot,0)!=(Word)(uintptr_t)ours){
        if(patch->address)forge_patch_disable(patch);
        forge_log(2,"[compat] %s: patch failed, entry %x",name,U(slot,0));
        return false;
    }
    if(slot_count<SLOT_MAX){
        slots[slot_count].slot=slot;slots[slot_count].ours=(Word)(uintptr_t)ours;slots[slot_count++].name=name;
    }
    return true;
}
static void slot_watch(void){
    for(unsigned i=0;i<slot_count;i++)
        if(!slots[i].told&&U(slots[i].slot,0)!=slots[i].ours){
            slots[i].told=true;
            forge_log(2,"[compat] %s: replaced by another mod, now %x",slots[i].name,U(slots[i].slot,0));
        }
}
static Word player_record(void){
    Word m=U(base,PLAYER_MANAGER);
    return m?call(PLAYER_RECORD,m,0,0,0):0;
}
static Word local_actor(void){
    Word m=U(base,PLAYER_MANAGER);
    return m?call(LOCAL_ACTOR,m,0,0,0):0;
}
static Word live_equip(void){
    Word a=local_actor();
    return a?U(a,EQUIP_RECORD):0;
}
static bool holding_greatsword(void){
    Word equip=live_equip(),record=player_record();
    if(equip)return B(equip,WEAPON_KIND)==GS_KIND;
    return record&&B(record,WEAPON_KIND)==GS_KIND;
}
static unsigned native_style_id(void){
    Word equip=live_equip(),record=player_record();
    if(equip)return B(equip,NATIVE_STYLE);
    return record?B(record,NATIVE_STYLE):0;
}
static bool english(void){
    Word p=U(base,0x1838eb8);
    Word ui=p?U(p,0):0;
    Word lang=ui?U(ui,0x24):7;
    return lang!=7&&lang!=8;
}
static const char *style_name(void){
    return english()?style_name_en:style_name_zh;
}
static bool selected_style(void){
    return rise_on&&holding_greatsword();
}
static bool rise_owns_greatsword(void){
    return selected_style()&&native_style_id()==0;
}
static void set_text(Word ui,Word node,Word part,const char *text){
    call(0x56ea08,ui,node,part,(Word)(uintptr_t)text);
}
static unsigned rise_style_node(void){
    return rise_swap?ALCHEMY_NODE:EXTRA_STYLE_NODE+rise_row-STOCK_STYLES;
}
static uint8_t prefs_book(unsigned mask){
    mask&=63;
    return (uint8_t)(mask&SK_STANCE?mask&~(unsigned)SK_HUNT:mask);
}
static void load_prefs(void){
    GsPrefs s;
    void *file;
    unsigned n;
    if(prefs_loaded)return;
    prefs_loaded=true;
    rise_on=false;
    if(!forge_fs_mountSaveData())return;
    file=fopen("savedata:/rise_greatsword.bin","rb");
    if(file){
        n=fread(&s,1,sizeof s,file);
        fclose(file);
        if(n>=8&&s.magic==SAVE_MAGIC){          /* up to R11: one set of skills */
            rise_on=s.rise!=0;prefs.book[0]=prefs_book(s.book[0]);
        }else if(n==sizeof s&&s.magic==SAVE_MAGIC2){
            rise_on=s.rise!=0;
            for(unsigned i=0;i<2;i++)prefs.book[i]=prefs_book(s.book[i]);
            prefs.focus=s.focus>3?3:s.focus;prefs.whisper=s.whisper>3?3:s.whisper;prefs.hints=s.hints!=0;
        }
    }
    forge_fs_unmountSaveData();
    prefs.rise=rise_on;
    scroll_use(false);
    forge_log(1,"[greatsword] prefs loaded rise=%u red=%u blue=%u focus=%u whisper=%u hints=%u",
        rise_on,prefs.book[0],prefs.book[1],prefs.focus,prefs.whisper,prefs.hints);
}
static bool save_prefs(const GsPrefs *s){
    void *file;
    bool ok=false;
    if(!forge_fs_mountSaveData())return false;
    file=fopen("savedata:/rise_greatsword.bin","wb");
    if(file){
        ok=fwrite(s,1,sizeof *s,file)==sizeof *s;
        if(fclose(file)!=0)ok=false;
    }
    forge_fs_unmountSaveData();
    if(ok){prefs=*s;rise_on=s->rise!=0;scroll_use(scroll_blue);}
    forge_log(1,"[greatsword] style rise=%u red=%u blue=%u focus=%u whisper=%u hints=%u saved=%u",
        s->rise,s->book[0],s->book[1],s->focus,s->whisper,s->hints,ok);
    return ok;
}
static bool select_style(bool enabled){
    if(rise_on==enabled)return true;
    GsPrefs s=prefs;
    s.rise=enabled;
    return save_prefs(&s);
}
static void label_current(Word menu){
    bool guild=U(menu,104)==0;
    bool selected=selected_style();
    call(0x56e530,menu,rise_style_node(),1,guild&&selected);
    if(!guild||!selected)return;
    for(unsigned i=STOCK_STYLES;i<rise_rows;i++)
        if(i!=rise_row)call(0x56e530,menu,EXTRA_STYLE_NODE+i-STOCK_STYLES,1,0);
    call(0x56e530,menu,GUILD_NODE,1,0);
    set_text(menu,0x55,1,style_name());
}
static void refresh_list(Word box,bool restore_selection){
    Word menu=U(box,4);
    Word list=U(menu,88);
    Word cursor=box+12;
    uint8_t row=B(cursor,13);
    call(0x54edec,cursor,rise_rows,1,0);
    if(rise_pages)call(0x54ee34,cursor,rise_rows,3,0);
    if(restore_selection&&U(menu,104)==0&&selected_style())
        row=(uint8_t)rise_row;
    else if(restore_selection&&row==rise_row)
        row=0;
    B(cursor,13)=row;
    call(0x5c5500,list,rise_rows,0,0);
    set_text(menu,rise_style_node(),2,style_name());
    label_current(menu);
    if(row<STOCK_STYLES||row==rise_row)
        call(0x548e24,box,0,0,0);
}

/* The pages behind the style row, after the hammer's scroll menu
 * (refs/.../rise_common/menu.inc: show_book_menu, close_book_menu,
 * update_book_menu, book_art_panel): both scrolls, the setup page and a list of
 * choices for one row. They borrow the six style rows. */
enum BookView { BOOK_CLOSED, BOOK_PAGE, BOOK_SETUP, BOOK_PICKER };
enum { BO_SETTINGS=SK_ROWS, BO_FOCUS, BO_WHISPER, BO_HINTS, BO_END, BOOK_ROWS=6 };
static enum BookView book_view;
static unsigned edit_book,pick_row;
static bool book_detail_visible,art_hidden,art_window,art_list;
static const uint8_t book_nodes[BOOK_ROWS]={7,8,9,10,0x46,0x47};
#define TXT(zh,en) (english()?en:zh)

static const char *skill_name(unsigned row,unsigned pick){
    static const char *const names[SK_ROWS][3][2]={
        {{"冲撞攻击","Tackle"},{"防御冲撞","Guard Tackle"}},
        {{"真・蓄力斩","True Charged Slash"},{"激昂斩","Rage Slash"}},
        {{"蓄力斩连段","Charged Slash Combo"},{"流斩连段","Surge Slash Combo"}},
        {{"金刚蓄力斩","Adamant Charged Slash"},{"一丝呵成架势","Strongarm Stance"},{"狩猎锋刃","Hunting Edge"}},
        {{"强化纳刀","Power Sheathe"},{"后退滑步","Silk Leap Back"}}
    };
    return names[row][pick][english()];
}
/* Chinese: Sunbreak's own text (from the user, 2026-12-30) with our controls on the
 * last line. The panel (menu_style_down, 586x170, 22 px letters, 10 px between
 * lines) takes 5 lines of 26; tools/r12/check_text.py checks that. */
static const char *skill_help(unsigned row,unsigned pick){
    static const char *const help[SK_ROWS][3][2]={
        {{"能承受住任何攻击的强韧撞击。\n"
          "就算受到攻击，也不会后仰或被击飞。\n"
          "蓄力中即将遭到攻击时使用吧。\n"
          "操作：蓄力中按 A",
          "Press A while charging to tackle\nthrough attacks."},
         {"将剑的侧面架起并向前进的招式。\n"
          "虽然比通常的冲撞攻击迟缓一些，\n"
          "但拥有防御判定，攻击力也更高。\n"
          "防御成功时可衍生强力的蓄力攻击。\n"
          "操作：蓄力中按 A，挡下攻击后按 X",
          "Press A while charging to guard and tackle.\nAfter a block, X goes to the last charge."}},
        {{"以强大伤害为傲的必杀蓄力斩。\n"
          "将高高抡起的武器砸向敌人2次。\n"
          "对怪物柔软而容易受伤的弱点部位\n"
          "若第1击命中，第2击将具有更高的威力。\n"
          "操作：强蓄力斩后推杆按 X",
          "Stick+X after a Strong Charged Slash:\ntwo heavy blows."},
         {"由独特架势施展的一击。\n"
          "其威力虽然不及真・蓄力斩，\n"
          "但若在摆出架势时受到伤害，\n"
          "就会震撼灵魂，燃烧心火，使威力上升。\n"
          "操作：强蓄力斩后推杆按 X",
          "Armored charge. Damage taken\nraises its power."}},
        {{"大剑的基本风格，凭借武器重量打出必杀一击。\n"
          "此连段以蓄力斩为中心，\n"
          "是许多猎人入门时学的常规狩猎方法。\n"
          "操作：X 蓄力斩，A 横扫，X+A 上捞",
          "X charge, A sweep, X+A rising slash."},
         {"此连段的风格偏重攻击，兼具了速度与威力，\n"
          "凭借武器的重量进行一套流斩，且斩击越来越强。\n"
          "虽然经过一定流程后才能衍生蓄力攻击，\n"
          "但很容易连续打出连击。\n"
          "操作：X、A、X+A 任意接三段，再推杆按 X",
          "Chain X, A and X+A freely. Stick+X after\nthe third hit for a strong charge."}},
        {{"使用翔虫，压低身体向前方迅速踏步，\n"
          "并释放强蓄力斩的招式。\n"
          "踏步时全身紧绷，甚至能承受住击飞攻击。\n"
          "操作：ZL+X，按住 X 接强蓄力",
          "Armored rush. Hold X to charge."},
         {"以铁虫丝暂时强化武器和手臂，化解攻击的招式。\n"
          "蓄力中或以蓄力为中心进行战斗时，\n"
          "可在化解攻击的同时，\n"
          "一口气集中力量进行更强大的攻击。\n"
          "操作：ZL+X，蓄力中按住 ZL",
          "Block a hit to strengthen the next attack.\nWhile charging, hold ZL."},
         {"十分大胆的招式，可使用翔虫在空中释放\n"
          "施加全身体重的回旋斩。\n"
          "命中时，猎人的身体会向上跳跃，\n"
          "并趁势使出蓄力斩…这便是此招式的真正目的。\n"
          "操作：ZL+X，命中后按 X 蓄力斩、ZR 突刺",
          "Leap and slash. After a hit, X charges a\nfalling slash, ZR a falling thrust."}},
        {{"使用翔虫迅速缩短距离并纳刀，\n"
          "为下一次攻击做准备的招式。纳刀后会暂时提升攻击力。\n"
          "既可缩短距离为下一次攻击做准备，\n"
          "也可拉开距离摆脱攻击，一种相当全能的招式。\n"
          "操作：推杆选方向，按 ZL+A",
          "Dash and sheathe. Attack is up for\na while."},
         {"使用翔虫快速向后方回避的招式。\n"
          "不仅可以顾及到蓄力时的破绽，\n"
          "还能持续蓄力并提升蓄力阶段，\n"
          "流斩连段衍生时也能持续，不会中断。\n"
          "操作：ZL+A，蓄力中也能用",
          "Leap back, also from a charge, and\ngo on to the next charge."}}
    };
    return help[row][pick][english()];
}
static unsigned book_options(unsigned option){       /* number of choices */
    return option==BO_SETTINGS?0:option==3?3:option<SK_ROWS||option==BO_HINTS?2:4;
}
static unsigned book_choice(unsigned option){
    if(option<SK_ROWS)return skill_pick(prefs.book[edit_book],option);
    return option==BO_FOCUS?prefs.focus:option==BO_WHISPER?prefs.whisper:option==BO_HINTS?prefs.hints:0;
}
static bool book_set(unsigned option,unsigned choice){
    GsPrefs s=prefs;
    if(choice>=book_options(option))return false;
    if(choice==book_choice(option))return true;
    if(option<SK_ROWS)s.book[edit_book]=(uint8_t)skill_with(s.book[edit_book],option,choice);
    else *(option==BO_FOCUS?&s.focus:option==BO_WHISPER?&s.whisper:&s.hints)=(uint8_t)choice;
    return save_prefs(&s);
}
static const char *book_label(unsigned option){
    static const char *const names[BO_END][2]={
        {"肩撞类型","Tackle Type"},{"蓄力类型","Charge Type"},{"基本连段","Combo"},
        {"铁虫丝技 ZL+X","Silkbind ZL+X"},{"铁虫丝技 ZL+A","Silkbind ZL+A"},{"大剑设置","GS Setup"},
        {"集中","Focus"},{"翔虫使","Wirebug Whisperer"},{"显示按键提示","Button Hints"}
    };
    return names[option][english()];
}
static const char *book_text(unsigned option,unsigned choice){
    static const char *const levels[4]={0,"Lv1","Lv2","Lv3"};
    if(option<SK_ROWS)return skill_name(option,choice);
    if(option==BO_SETTINGS)return 0;
    if(option==BO_HINTS)return choice?TXT("开启","On"):TXT("关闭","Off");
    return choice?levels[choice]:TXT("关闭","Off");
}
static const char *book_help(unsigned option,unsigned choice){
    static const char *const focus[4][2]={
        {"不附带集中。装备自带的集中照常有效。","No built-in Focus. Focus on your\nequipment still works."},
        {"蓄力所需时间缩短 5%。","Charge attacks fill 5% faster."},
        {"蓄力所需时间缩短 10%。","Charge attacks fill 10% faster."},
        {"蓄力所需时间缩短 15%。","Charge attacks fill 15% faster."}};
    static const char *const whisper[4][2]={
        {"不附带翔虫使。","No built-in Wirebug Whisperer."},
        {"崛起中只延长野生翔虫的停留时间，\n本作没有野生翔虫，没有实际效果。","In Rise this only keeps wild Wirebugs\nlonger. No effect here."},
        {"翔虫受身用掉的翔虫恢复更快（+25%）。","Wirebugs spent on Wirefall recover\n25% faster."},
        {"在 2 级基础上，站在地面时\n翔虫恢复更快（+20%）。","As level 2. Wirebugs also recover 20%\nfaster on the ground."}};
    if(option<SK_ROWS)return skill_help(option,choice);
    switch(option){
        case BO_FOCUS:return focus[choice][english()];
        case BO_WHISPER:return whisper[choice][english()];
        case BO_HINTS:return TXT("显示当前书页可用的操作。\n关闭后操作不变，仍显示书页图标。","Show what the active scroll can do.\nThe scroll icon stays when off.");
        default:return TXT("红蓝书共用：自带的集中、翔虫使\n和按键提示。","For both scrolls: built-in Focus, Wirebug\nWhisperer and button hints.");
    }
}
static void book_prompt(Word box,const char *text){
    Word root=U(base,0x1838bd8),gui=root?U(root,0):0;
    Word screen=gui?call(0x55d2b4,gui,0,0,0):0,help=screen?call(0x65cb3c,screen,4,0,0):0;
    if(!help)return;
    H(help,0x5a)=0;
    call(0x54a7b0,box,0,0,0);
    if(text)((Call)(uintptr_t)U(U(help,0),0x64))(help,(Word)(uintptr_t)text,0,0);
}
/* the fourth widget is in our own menu_style (tools/r12/build_menu.py) */
static bool book_values(Word menu){
    Word layout=U(menu,0x24),rows=layout?U(layout,0xf8):0,row=rows?U(rows,4*book_nodes[0]):0;
    Word root=row?U(row,0xdc):0,scene=root?U(root,0x9c):0;
    return scene&&H(scene,4)==4;
}
/* GU's Hunter Arts preview lies under the seventh row */
static void book_art_panel(Word menu,bool hide){
    if(hide&&!art_hidden){
        Word layout=U(menu,0x24);
        art_window=call(0x545600,layout,12,0,0)!=0;
        art_list=call(0x545600,layout,13,0,0)!=0;
        art_hidden=true;
    }
    if(!art_hidden)return;
    call(0x56e528,menu,12,!hide&&art_window,0);
    call(0x56e528,menu,13,!hide&&art_list,0);
    art_hidden=hide;
}
static unsigned book_count(enum BookView view){
    return view==BOOK_PICKER?book_options(pick_row):view==BOOK_SETUP?BO_END-BO_FOCUS:BOOK_ROWS;
}
static unsigned book_option(enum BookView view,unsigned row){
    return view==BOOK_PICKER?pick_row:view==BOOK_SETUP?BO_FOCUS+row:row;
}
static void book_show(Word box,enum BookView view,unsigned row){
    Word menu=U(box,4),down=U(box,8);
    if(book_view==BOOK_CLOSED)book_detail_visible=call(0x545600,U(down,0x24),6,0,0)!=0;
    book_art_panel(menu,true);
    call(0x56e528,down,6,0,0);
    bool values=book_values(menu);
    if(values&&book_view!=view)
        for(unsigned i=0;i<BOOK_ROWS;i++)call(0x56e530,menu,book_nodes[i],3,0);
    book_view=view;
    unsigned count=book_count(view);
    call(0x54edec,box+12,count,1,0);
    B(box,25)=(uint8_t)row;
    call(0x5c5500,U(menu,88),count,0,0);
    const char *title=edit_book?TXT("蓝书替换技","Blue Scroll"):TXT("红书替换技","Red Scroll");
    const char *prompt=TXT("L/R 切换书页  X 大剑设置  A 选择  B 返回","L/R Scroll   X Setup   A Edit   B Back");
    if(view!=BOOK_PAGE){
        title=book_label(view==BOOK_SETUP?BO_SETTINGS:pick_row);
        prompt=view==BOOK_SETUP?TXT("A 选择  B 返回","A Select   B Back"):TXT("A 确定  B 返回","A Confirm   B Back");
    }
    set_text(menu,5,3,title);
    for(unsigned i=0;i<count;i++){
        unsigned option=book_option(view,i),current=book_choice(option);
        const char *text=book_label(option),*value=book_text(option,current);
        bool marked=false;
        if(view==BOOK_PICKER){text=book_text(option,i);marked=i==current;}
        else if(!values){
            /* without our menu file: the choice takes the place of the label */
            if(option<SK_ROWS)text=value;
            if(view==BOOK_SETUP)marked=current!=0;
        }
        set_text(menu,book_nodes[i],2,text);
        call(0x56e530,menu,book_nodes[i],1,marked);
        if(values&&view!=BOOK_PICKER){
            call(0x56e530,menu,book_nodes[i],3,value!=0);
            if(value)set_text(menu,book_nodes[i],3,value);
        }
    }
    call(0x548e24,box,0,0,0);
    book_prompt(box,prompt);
}
static void book_close(Word box){
    Word menu=U(box,4),root=U(base,0x1838bd4),messages=root?U(root,0):0;
    if(book_values(menu))
        for(unsigned i=0;i<BOOK_ROWS;i++)call(0x56e530,menu,book_nodes[i],3,0);
    book_view=BOOK_CLOSED;
    call(0x56e528,U(box,8),6,book_detail_visible,0);
    for(unsigned i=0;messages&&i<BOOK_ROWS;i++)
        call(0x56e808,menu,book_nodes[i],2,call(0x55bc4c,messages,1,U(base,0x16398f0+4*i),0));
    set_text(menu,5,3,TXT("选择风格","Select Style"));
    call(0x638c20,menu,U(menu,100),U(menu,104),0);
    B(box,25)=(uint8_t)rise_row;
    refresh_list(box,false);
    book_art_panel(menu,true);
    book_prompt(box,0);
}
static void book_back(Word box){
    if(pick_row>=BO_FOCUS)book_show(box,BOOK_SETUP,pick_row-BO_FOCUS);
    else book_show(box,BOOK_PAGE,pick_row);
}
static void book_update(Word box,Word pressed){
    unsigned row=B(box,25);
    /* X only does something here: take it from the hunter's pad word as well */
    pressed|=pad_pressed()&PAD_X;
    if(book_view==BOOK_PAGE&&(pressed&PAD_X))forge_log(1,"[greatsword] setup by X");
    if(pressed&PAD_B){
        if(book_view==BOOK_PICKER)book_back(box);
        else if(book_view==BOOK_SETUP)book_show(box,BOOK_PAGE,BO_SETTINGS);
        else book_close(box);
        call(0x54f260,0,2,0,0);
    }else if(book_view==BOOK_PAGE&&(pressed&(PAD_L|PAD_R))){
        edit_book^=1;
        book_show(box,BOOK_PAGE,row);
        call(0x54f260,0,0,0,0);
    }else if(book_view==BOOK_PAGE&&((pressed&PAD_X)||((pressed&PAD_A)&&row==BO_SETTINGS))){
        book_show(box,BOOK_SETUP,0);
        call(0x54f260,0,1,0,0);
    }else if(pressed&0x50){             /* up, down */
        call(0x54ee98,box+12,pressed&0x50,0,0);
        call(0x548e24,box,0,0,0);
    }else if((pressed&PAD_A)&&row<book_count(book_view)){
        if(book_view!=BOOK_PICKER){
            pick_row=book_option(book_view,row);
            book_show(box,BOOK_PICKER,book_choice(pick_row));
            call(0x54f260,0,1,0,0);
            return;
        }
        bool ok=book_set(pick_row,row);
        call(0x54f260,0,ok?6:3,0,0);
        if(ok)book_back(box);
        else set_text(U(box,8),3,2,TXT("保存失败，请重试。","Could not save. Please try again."));
    }
}
static Word describe(Word down,Word kind,Word row,Word page){
    /* the other mod's list may have written Alchemy's name again */
    if(style_ready&&style_box&&rise_swap&&down==U(style_box,8)&&!kind&&book_view==BOOK_CLOSED)
        set_text(U(style_box,4),ALCHEMY_NODE,2,style_name());
    if(!style_ready||!style_box||down!=U(style_box,8)||kind||(book_view==BOOK_CLOSED&&row!=rise_row))
        return native_description?native_description(down,kind,row,page):0;
    Word result=native_description?native_description(down,kind,0,page):0;
    if(book_view!=BOOK_CLOSED){
        if(row>=book_count(book_view))row=0;
        unsigned option=book_option(book_view,row),choice=book_view==BOOK_PICKER?row:book_choice(option);
        const char *text=book_text(option,choice);
        set_text(down,2,2,option<SK_ROWS&&text?text:book_label(option));
        set_text(down,3,2,book_help(option,choice));
        call(0x56e528,down,6,0,0);
        static unsigned told;
        if(told<40){told++;forge_log(1,"[greatsword] help view=%u option=%u choice=%u",book_view,option,choice);}
        return result;
    }
    set_text(down,2,2,style_name());
    set_text(down,3,2,selected_style()?
        TXT("已装备崛起风格，任务中不使用狩技。\n按 A 设置红书、蓝书的替换技。","Rise Style is equipped. No Hunter Arts.\nPress A to edit both scrolls."):
        TXT("选择后使用崛起的大剑动作、替换技和翔虫。\n默认仍为公会风格。","Rise's great sword moves, switch skills\nand Wirebugs."));
    return result;
}
static Word open_menu(Word box,Word menu,Word down,Word flags){
    Word result=native_open?native_open(box,menu,down,flags):0;
    unsigned total;
    style_box=0;
    book_view=BOOK_CLOSED;
    pending_choice=art_hidden=false;
    load_prefs();
    if(!style_ready||!menu||!down||U(box,128)!=1||U(menu,100)!=GS_KIND||
       !holding_greatsword())
        return result;
    total=FIELD(uint16_t,box,32);
    if(total<STOCK_STYLES||total>LIST_ROWS){
        forge_log(2,"[greatsword] style list has %u rows, no place for Rise Style",total);
        return result;
    }
    rise_swap=total==LIST_ROWS;
    rise_pages=total>STOCK_STYLES&&U(box,40)==3;
    rise_row=rise_swap?ALCHEMY_ROW:rise_pages?7:STOCK_STYLES;
    rise_rows=rise_swap?LIST_ROWS:rise_row+1;
    style_box=box;
    edit_book=pick_row=0;
    refresh_list(box,true);
    book_art_panel(menu,rise_rows>7||B(box,25)==rise_row);
    forge_log(1,"[greatsword] style box row=%u of %u alchemy=%u rise=%u guild=%u kind=%u style=%u",
        rise_row,rise_rows,!rise_swap,rise_on,U(menu,104)==0,GS_KIND,native_style_id());
    return result;
}
static void begin_confirmation(Word box,bool select_rise){
    pending_choice=select_rise;
    B(box,120)=0;
    U(box,128)=2;
    call(0x54ecc0,box+12,0,0,0);
    call(0x54ecc0,box+84,0,0,0);
    call(0x54f260,0,1,0,0);
    call(0x54ecc0,box+12,1,0,0);
    call(0x54ecc0,box+84,1,0,0);
}
static Word tick_menu(Word box,Word b,Word c,Word d){
    unsigned state,next;
    uint8_t row;
    Word menu,pad,pressed;
    bool selected;
    if(!style_ready||!box||box!=style_box)
        return style_native_tick?style_native_tick(box,b,c,d):0;
    state=U(box,128);
    row=B(box,25);
    menu=U(box,4);
    if(state==1){
        pad=U(base,MENU_PAD);
        pressed=pad?U(pad,MENU_PRESSED):0;
        selected=U(menu,104)==0&&selected_style();
        if(book_view!=BOOK_CLOSED){
            book_update(box,pressed);
            return 1;
        }
        if((pressed&(PAD_A|PAD_X))&&row==rise_row&&selected){
            edit_book=scroll_blue;
            /* X goes to the setup page at once, here as on the scroll pages */
            book_show(box,pressed&PAD_A?BOOK_PAGE:BOOK_SETUP,0);
            call(0x54f260,0,1,0,0);
            return 1;
        }
        if((pressed&PAD_A)&&(row==rise_row||(row==0&&selected))){
            begin_confirmation(box,row==rise_row);
            return 1;
        }
    }
    if(state==3&&row==rise_row)B(box,25)=0;
    Word result=style_native_tick?style_native_tick(box,b,c,d):0;
    next=U(box,128);
    if(state==3&&next==4&&!select_style(pending_choice)){
        pending_choice=false;
        call(0x54f260,0,3,0,0);
    }
    if(state==4&&next==5&&pending_choice&&selected_style()&&U(menu,100)==GS_KIND){
        /* GU has applied Guild; leave its Hunter Arts screen in the same tick and
         * go to the switch skills (hammer's menu.inc) */
        pending_choice=false;
        call(0x548f94,box,1,0,0);
        edit_book=0;
        book_show(box,BOOK_PAGE,0);
        return result;
    }
    if(next==5&&next!=state){
        if(state==1||state==2)select_style(false);
        pending_choice=false;
        book_art_panel(menu,false);
        label_current(menu);
    }
    if(next==1&&next!=state){
        pending_choice=false;
        refresh_list(box,false);
    }
    if(next==1)book_art_panel(menu,rise_rows>7||B(box,25)==rise_row);
    if(!next){
        style_box=0;
        book_view=BOOK_CLOSED;
        pending_choice=false;
    }
    return result;
}
static bool shows_rise_style(Word record){
    Word local=player_record();
    return record&&local&&record==local&&holding_greatsword()&&
        native_style_id()==0&&rise_on;
}
static Word status_large(Word ui,Word record,Word detail,Word d){
    Word result=native_status_large?native_status_large(ui,record,detail,d):0;
    if(ui&&shows_rise_style(record)){
        set_text(ui,0x5c,1,style_name());
        if(detail){
            set_text(ui,0x14,1,style_name());
            set_text(ui,0x14,2,english()?
                "Great Sword only. Select Guild to restore native moves.":
                "大剑专用。切回公会后原版动作恢复。");
        }
    }
    return result;
}
static Word status_small(Word ui,Word b,Word c,Word d){
    Word result=native_status_small?native_status_small(ui,b,c,d):0;
    if(ui&&shows_rise_style(U(ui,76)))set_text(ui,0x69,2,style_name());
    return result;
}
static void install_style_entry(void){
    static const void *const detours[]={describe,tick_menu,open_menu};
    Call *originals[]={&native_description,&style_native_tick,&native_open};
    unsigned i;
    if(style_ready)return;
    for(i=0;i<3;i++){
        if(!morph_weapon_entry(style_sites[i].address,style_sites[i].first,style_sites[i].second)){
            forge_log(2,"[greatsword] style entry %x unavailable, Guild retained",style_sites[i].address);
            return;
        }
    }
    for(i=0;i<3;i++){
        forge_hook_create((void*)(uintptr_t)(base+style_sites[i].address),(void*)detours[i],(void**)originals[i]);
        if(!*originals[i]){
            forge_log(2,"[greatsword] style hook skipped %x",style_sites[i].address);
            return;
        }
    }
    for(i=0;i<2;i++){
        if(!morph_weapon_entry(status_sites[i].address,0xe92d4ff0,status_sites[i].second)){
            forge_log(2,"[greatsword] status %x unavailable",status_sites[i].address);
            continue;
        }
        if(i==0)
            forge_hook_create((void*)(uintptr_t)(base+status_sites[i].address),(void*)status_large,(void**)&native_status_large);
        else
            forge_hook_create((void*)(uintptr_t)(base+status_sites[i].address),(void*)status_small,(void**)&native_status_small);
    }
    style_ready=true;
    load_prefs();
    forge_log(1,"[greatsword] style menu ready, Guild retained");
}
static void poll_style(void){
    static int last=-1;
    int now;
    Word actor=local_actor();
    if(!actor||!holding_greatsword())return;
    now=rise_owns_greatsword()?1:0;
    if(now==last)return;
    last=now;
    if(now)
        forge_log(1,"[greatsword] Rise Style selected, kind=%u style=%u vt=%x",
            GS_KIND,native_style_id(),actor?U(actor,0)-base:0);
    else
        forge_log(1,"[greatsword] Guild style active, kind=%u style=%u rise=%u",
            B(live_equip()?live_equip():player_record(),WEAPON_KIND),
            native_style_id(),rise_on);
}
