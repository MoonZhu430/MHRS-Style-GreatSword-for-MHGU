/* R7.1 ground driver (hammer-style takeover, see refs/.../rise_hammer/hammer.c
 * tick()/update()).
 *
 * GU stays in charge of ENTERING an attack: its own request (16:n) is never
 * blocked and its first group-16 tick (phase 0: draw flag, aiming, weapon
 * state) runs untouched. From the next tick on this file owns the action: the
 * native group-16 tick is skipped and the Rise charge tree below runs instead.
 * Skipping it is required, not cosmetic: GU's handlers gate on hard-coded clip
 * frames (16:31 = 0x1162258 waits for frame 34 and 66), so a Rise clip of
 * another length dead-locks them (R4.2a, 22-frame clip).
 *
 * LEAVING is always a native request (1:0 idle or 1:6 roll). The native group-1
 * tick then binds the pose itself on the following tick; nothing is bound here
 * on the tick of a group change.
 *
 * Moves, windows, entry frames and blends are Rise's own values, read from
 * GreatSword.motfsm2 (node numbers in the comments). The three hold loops were
 * matched by pose: 104 end -> 111, 320/321/322/323 end -> 114, 325/326/343 end
 * -> 118 (0-1 degree mean bone difference). */
enum {
    DR_TICK_SLOT=0x320, DR_TICK_ORIG=0x2b8178, DR_REQUEST=0x2831e0,
    DR_INTENT=0x27f678, DR_PHASE=5, DR_AIR=0x2505, DR_YAW=0xfec, DR_WANT=0x14a0,
    DR_STICK=0x1410, DR_RATE=0x14b0, DR_RATE2=0x50c,
    DR_CHARGE_MAX=240,          /* PlayerUserDataGreatSword.TameTimeMax */
    DR_CHORD=3, DR_STALL=30, DR_TURN=8192, DR_ZL_WAIT=6, DR_GRANT_HOLD=90 /* frames it can be held; own value */,
    DR_AIM_MAX=16384, DR_DRAW=0x2a2560,
    DR_WALK_SLOT=0x31c, DR_WALK_ORIG=0x2e5810,
    /* Own value: how long a press waits for its window (longer while the
     * button stays down). Rise's per-edge PreFrame still applies on top. */
    DR_BUFFER=30,
    /* 0x80: run the clip clock during the blend, 0x01: frame tests treat it so
     * (0x53a1dc, bits tested at 0x53a378 and 0x280c48). With flags 0 every
     * link stood still for its whole blend. Same value as the hammer. */
    DR_FLAGS=0x81,
    /* native charge: 0x2ad4dc clears timer and level, 0x1167fec adds one tick
     * and fires the level-up flash itself, vt+0x8a8 starts/stops the glow,
     * 0x28272c is the flash (native first stage: 0x1161c00) */
    DR_CH_RESET=0x2ad4dc, DR_CH_TICK=0x1167fec, DR_CH_GLOW=0x11688d0,
    DR_CH_FLASH=0x28272c, DR_CH_AT=0x2550,
    /* 103 is held up to here, then 104 takes over: 103 at 32-33 is 104's first
     * pose (3 degrees), its last frames are already the swing (102 at 12, 8
     * degrees). Node 3973 -> 3974 is a user variable, not MotionEnd. */
    DR_HOLD_AT=33,
    DR_DRAWN=35,        /* an attack can follow the draw (edges of node 2) */
    /* own value: the thumb leaves X just before it reaches A */
    DR_SLIP=12,
    DR_CH_LEVEL=0x2b72, DR_CH_TIME=0x2b74,
    DR_ENTRY=19,                /* GU's own standing charge */
    DR_ROLL_FROM=30,            /* own value; GU itself leaves the roll at 34 */
    DR_BACK=0x6000,             /* own value: stick this far off is "backwards" (node 3995) */
    DR_GUARD_TO=120             /* node 3893: guard tag up to this motion frame */
};
/* commands, in Rise CmdType terms: 4=X+A, 1=A, 139=stick+X, 2=X, 24=B */
enum { DC_NONE, DC_XA, DC_A, DC_FX, DC_X, DC_B };
enum { DK_LINK, DK_HOLD1, DK_HOLD, DK_MOVE };
enum {
    DS_IDLE,
    DS_C1, DS_C1B, DS_C1D, DS_C1L, DS_R1,           /* charged slash */
    DS_TO_C2, DS_TO_C2S, DS_TO_C2W, DS_TO_C2T, DS_C2L, DS_R2,  /* strong */
    DS_TO_C3, DS_TO_C3T, DS_TO_C3N, DS_C3L, DS_R3,             /* true */
    DS_TO_BLOW, DS_BLOW,                    /* side blow */
    DS_TO_WIDE, DS_WIDE, DS_WIDE_X,         /* wide slash */
    DS_TO_WIDEK, DS_TO_WIDEK2, DS_TO_WIDEN, DS_WIDEK,
    DS_NAGI,                                /* strong wide slash */
    DS_TO_RISE, DS_RISE, DS_TO_RISEK, DS_TO_RISEK1, DS_RISEK,  /* rising slash */
    DS_WIDE_C1, DS_RISE_C1,                 /* back into normal charge */
    DS_TACKLE1, DS_TACKLE2, DS_STAMP, DS_TO_TACKLE,
    /* R9 switch skill A: guard tackle */
    DS_GT1, DS_GT2, DS_GT_ROLL, DS_GT_WIDE, DS_GT_STAMP,
    /* new ways into a charge; keep DS_TO_C2V..DS_RG_L2 together (dr_charging) */
    DS_TO_C2V, DS_TO_C2H, DS_TO_C2R, DS_TO_C3G,
    /* B: rage slash */
    DS_RG_2, DS_RG_N, DS_RG_T, DS_RG_G, DS_RG_L, DS_RG_L2,
    DS_RG_BACK, DS_RG,
    /* D: surge slash combo; keep DS_V1D..DS_RS3 together. _A from the vertical
     * slash, _B rising / sweeping, _C the third pair, _D late or from outside;
     * _N = the same move entered after its hit */
    DS_V1D, DS_V1, DS_SW1_IN, DS_SW1, DS_RS1_IN, DS_RS1,
    DS_V2_A, DS_V2_B, DS_V2, DS_V2N, DS_SW2_A, DS_SW2_B, DS_SW2_C, DS_SW2_D, DS_SW2,
    DS_RS2_A, DS_RS2_B, DS_RS2_D, DS_RS2, DS_RS2N,
    DS_V3_A, DS_V3_B, DS_V3_D, DS_V3, DS_SW3_B, DS_SW3_C, DS_SW3_D, DS_SW3, DS_SW3N,
    DS_RS3_A, DS_RS3_B, DS_RS3_D, DS_RS3,
    /* R10 silkbinds. Adamant charged slash */
    DS_AD, DS_AD_OUT, DS_R2A,
    /* power sheathe: forward, left, right, back */
    DS_SH_F, DS_SH_L, DS_SH_R, DS_SH_B,
    /* leap back from a move, and the surge slash that can follow it */
    DS_BK, DS_V2_W,
    /* strongarm stance: from standing, turned round, from the four charges */
    DS_ST, DS_ST_B, DS_ST_C1, DS_ST_C2, DS_ST_C3, DS_ST_RG, DS_ST_L, DS_ST_END, DS_ST_OK,
    DS_SW3_S, DS_RS3_S,
    /* silkbinds that charge; keep together (dr_charging) */
    DS_BK_S, DS_BK_T, DS_BK_G, DS_BK_C2, DS_BK_C3, DS_BK_RG, DS_AD_C, DS_AD_L,
    DS_ST_X, DS_ST_XJ, DS_ST_XL, DS_ST_T, DS_ST_G, DS_ST_TL, DS_ST_GL,
    /* X with the sword sheathed: let go early; standing (GU's own draw); X out of a roll with surge */
    DS_C1T, DS_DRAW, DS_V1R,
    /* R12.6 surge: stick+X out of the scroll swap's evade; X soon after a blocked hit */
    DS_V1E, DS_V3_E,
    /* R11 Hunting Edge: run-up; in the air (keep DS_HE_J..DS_FTL together, af_is): leap,
     * falling, spring off the blow; charged slash; charged thrust; plain thrust */
    DS_HE,
    DS_HE_J, DS_HE_F, DS_HE_K, DS_AC, DS_ACL, DS_AR, DS_ARL, DS_TC, DS_TCL, DS_TR, DS_TRL, DS_FT, DS_FTL,
    /* landings, and the thrust's way into the strong charge */
    DS_HE_L, DS_LS, DS_AL, DS_TL, DS_FL, DS_T_C2,
    /* R12 charged slash out of a wiredash: charge, slash, landings (keep the first four together, af_is) */
    DS_WC, DS_WCL, DS_WR, DS_WRL, DS_WL, DS_WE, DS_WE_X, DS_WE_A,
    /* scroll swap with the sword drawn, and the evades out of it */
    DS_SWAP, DS_EV_F, DS_EV_R, DS_EV_L, DS_EV_B,
    /* wiredash, dash.inc; keep DS_D_HM..DS_D_SWR together and in this order.
     * Casts: high, low (moving, standing), aimed; in the air. Pulls and their loops.
     * Hang, let go, dodge, Wirefall, landings, sheathed swap (standing, moving) */
    DS_D_HM, DS_D_HS, DS_D_LM, DS_D_LS, DS_D_AM, DS_D_AH, DS_D_AL, DS_D_AA,
    DS_D_FH, DS_D_FHL, DS_D_FL, DS_D_FLL, DS_D_FA, DS_D_FAL, DS_D_FU, DS_D_FUL, DS_D_FD, DS_D_FDL,
    DS_D_HANG, DS_D_HANGL, DS_D_OFF, DS_D_OFFL, DS_D_DODGE, DS_D_WF, DS_D_WF2, DS_D_WFL,
    DS_D_L70, DS_D_L71, DS_D_L72, DS_D_L73, DS_D_L74, DS_D_L8, DS_D_L4, DS_D_SW, DS_D_SWR,
    DS_COUNT, DS_ROLL=254
};
enum { DR_EDGES=10 };
typedef struct { uint8_t cmd, to; uint8_t start, end, pre, blend; } DrEdge;
/* frame from which a held stick ends the move (ConditionStick 8 -> node 12) */
static const uint16_t dr_walk[DS_COUNT]={
    [DS_R1]=150,[DS_R2]=175,[DS_R3]=350,[DS_BLOW]=110,[DS_WIDE]=150,[DS_WIDEK]=150,
    [DS_NAGI]=210,[DS_RISE]=250,[DS_RISEK]=250,[DS_TACKLE1]=140,[DS_TACKLE2]=140,[DS_STAMP]=185,
    [DS_GT1]=185,[DS_GT2]=185,[DS_RG]=300,
    [DS_V1]=180,[DS_SW1]=185,[DS_RS1]=165,[DS_V2]=120,[DS_V2N]=120,[DS_SW2_C]=155,[DS_SW2]=155,
    [DS_RS2]=185,[DS_RS2N]=185,[DS_V3]=195,[DS_SW3]=200,[DS_SW3N]=200,[DS_RS3]=210,
    [DS_R2A]=180,[DS_SH_F]=98,[DS_SH_L]=95,[DS_SH_R]=95,[DS_SH_B]=98,[DS_BK]=105,[DS_ST_END]=70,[DS_ST_OK]=100,
    [DS_LS]=40,[DS_AL]=180,[DS_TL]=120,[DS_FL]=120,
    [DS_WL]=300,[DS_WE]=155,[DS_SWAP]=70,[DS_EV_F]=135,[DS_EV_R]=130,[DS_EV_L]=130,[DS_EV_B]=135
};
/* motion frames in which a silkbind can follow (tools/r9/wires.py, CmdType 37;
 * end 0 = to the end of the clip). Charge holds are always open. */
static const struct { uint16_t start,end; } dr_wires[DS_COUNT]={
    [DS_R1]={48,102},[DS_R2]={70,158},[DS_BLOW]={56,80},[DS_WIDE]={78,0},[DS_WIDEK]={78,104},
    [DS_NAGI]={112,174},[DS_RISE]={116,0},[DS_RISEK]={116,192},[DS_TACKLE1]={42,90},[DS_TACKLE2]={42,90},
    [DS_STAMP]={132,0},[DS_GT1]={100,150},[DS_GT2]={100,150},[DS_R3]={170,300},[DS_RG]={120,300},[DS_V1D]={74,0},
    [DS_V1]={74,0},[DS_SW1]={75,0},[DS_RS1]={80,0},[DS_V2]={105,0},[DS_V2N]={105,0},
    [DS_SW2]={70,0},[DS_RS2]={80,0},[DS_RS2N]={80,0},[DS_V3]={150,0},[DS_SW3]={135,0},
    [DS_SW3N]={135,0},[DS_RS3]={150,0},[DS_SW2_C]={70,0},[DS_R2A]={70,158},
    [DS_HE_L]={160,0},[DS_LS]={40,0},[DS_AL]={70,0},[DS_TL]={50,0},[DS_FL]={22,147},
    [DS_WL]={90,0},[DS_WE]={90,0},[DS_SWAP]={70,0},[DS_EV_F]={70,0},[DS_EV_R]={70,0},[DS_EV_L]={70,0},[DS_EV_B]={70,0}
};
/* motion frame from which a way into a charge counts (GreatSwordAddTameTime.frame).
 * Before it the sword is still on its way up; not listed = from the first frame. */
static const uint8_t dr_tame[DS_COUNT]={
    [DS_C1]=10,[DS_C1D]=26,[DS_RISE_C1]=20,
    [DS_TO_C2]=30,[DS_TO_C2S]=24,[DS_TO_C2W]=48,[DS_TO_C2T]=28,[DS_T_C2]=50,
    [DS_TO_C2V]=30,[DS_TO_C2H]=30,[DS_TO_C2R]=30,[DS_BK_C2]=30,
    [DS_TO_C3]=30,[DS_TO_C3N]=30,[DS_TO_C3G]=18,
    [DS_RG_2]=50,[DS_RG_N]=50,[DS_RG_T]=30,[DS_RG_G]=18
};
_Static_assert(DS_COUNT<DS_ROLL,"states fit in a byte");
typedef struct {
    uint16_t mot; uint8_t kind, next, entry, blend; /* clip end -> next@entry */
    DrEdge e[DR_EDGES];
} DrState;
/* every surge move can start the combo over (nodes 4176, 4120, 4119) */
#define DR_AGAIN(at,pre,xa,x,a) {DC_XA,DS_RS1,at,0,pre,xa},{DC_X,DS_V1,at,0,pre,x},{DC_A,DS_SW1_IN,at,0,pre,a}
#define DR_E_V2 { \
    {DC_XA,DS_RS3_A,64,80,20,6},{DC_A,DS_SW3,64,80,20,6},{DC_X,DS_V3_A,64,80,10,10}, \
    {DC_XA,DS_RS3_D,110,125,30,10},{DC_A,DS_SW3_D,110,125,30,10},{DC_X,DS_V3_D,110,125,30,10}, \
    DR_AGAIN(125,15,10,10,10),{DC_B,DS_ROLL,95,0,20,0}}
#define DR_E_SW2 { \
    {DC_XA,DS_RS3,70,125,20,10},{DC_X,DS_V3,70,125,20,10},{DC_A,DS_SW3_B,70,125,20,10}, \
    DR_AGAIN(155,30,10,10,10),{DC_B,DS_ROLL,70,0,20,0}}
#define DR_E_RS2 { \
    {DC_XA,DS_RS3_B,80,130,25,10},{DC_X,DS_V3_B,80,130,20,10},{DC_A,DS_SW3_C,80,130,20,10}, \
    DR_AGAIN(165,30,10,10,10),{DC_B,DS_ROLL,90,0,20,0}}
#define DR_E_SW3 { \
    {DC_FX,DS_TO_C2H,90,160,30,10},DR_AGAIN(195,20,10,10,10),{DC_B,DS_ROLL,105,0,20,0}}
static const DrState dr_states[DS_COUNT]={
 [DS_C1]    ={103,DK_HOLD1,DS_C1B,0,10,{{0}}},                          /* 3973 */
 [DS_C1B]   ={104,DK_LINK,DS_C1L,0,10,{{DC_A,DS_TACKLE1,0,0,0,10}}},     /* 3974; Rise opens this in 4028, 22 frames later */
 [DS_C1D]   ={126,DK_LINK,DS_C1L,0,4,{{0}}},                            /* 3989, sword on the back */
 [DS_C1T]   ={301,DK_LINK,DS_R1,32,4,{{0}}},                            /* 3990 -> 3958 */
 [DS_DRAW]  ={2,DK_LINK,DS_C1,0,10,{{0}}},                              /* 2 wp_on, GU's clip */
 [DS_V1R]   ={391,DK_LINK,DS_V1D,45,0,{{0}}},                           /* 4134 -> 4133 */
 [DS_V1E]   ={356,DK_LINK,DS_V1D,45,0,{{0}}},                           /* 4137 -> 4133 */
 [DS_V3_E]  ={370,DK_LINK,DS_V3,44,0,{{0}}},                            /* 4158 -> 4146 */
 /* R11, air.inc decides what follows in the air */
 [DS_HE]    ={151,DK_LINK,DS_HE_J,0,0,{{0}}},                           /* 3839 */
 [DS_HE_J]  ={152,DK_LINK,DS_HE_F,0,10,{{0}}},                          /* 3840 */
 [DS_HE_F]  ={154,DK_LINK,DS_HE_F,0,10,{{0}}},                          /* 3841 */
 [DS_HE_K]  ={153,DK_LINK,DS_HE_K,0,10,{{0}}},                          /* 3849, 3850 */
 [DS_AC]    ={139,DK_LINK,DS_ACL,0,10,{{0}}},                           /* 3844, 3886 */
 [DS_ACL]   ={140,DK_LINK,DS_ACL,0,10,{{0}}},                           /* 4052, 3885 */
 [DS_AR]    ={183,DK_LINK,DS_ARL,0,10,{{0}}},                           /* 3846, 3872 */
 [DS_ARL]   ={184,DK_LINK,DS_ARL,0,10,{{0}}},                           /* 3847, 3883 */
 [DS_TC]    ={176,DK_LINK,DS_TCL,0,10,{{0}}},                           /* 3853 */
 [DS_TCL]   ={177,DK_LINK,DS_TCL,0,10,{{0}}},                           /* 3852 */
 [DS_TR]    ={174,DK_LINK,DS_TRL,0,0,{{0}}},                            /* 3855 */
 [DS_TRL]   ={175,DK_LINK,DS_TRL,0,0,{{0}}},                            /* 3854 */
 [DS_FT]    ={164,DK_LINK,DS_FTL,0,10,{{0}}},                           /* 4019 */
 [DS_FTL]   ={165,DK_LINK,DS_FTL,0,10,{{0}}},                           /* 4026 */
 [DS_HE_L]  ={117,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,160,0,0,0}}},      /* 3842 */
 [DS_LS]    ={78,DK_MOVE,DS_IDLE,0,0,{                                  /* 586 */
    {DC_XA,DS_TO_RISE,40,0,20,10},{DC_X,DS_C1,40,0,20,10},{DC_A,DS_TO_WIDE,40,0,20,10},{DC_B,DS_ROLL,40,0,20,0}}},
 [DS_AL]    ={105,DK_MOVE,DS_IDLE,0,0,{                                 /* 3845, 3848; without the leap 3873, 3874 */
    {DC_FX,DS_TO_C2,70,0,10,10},{DC_X,DS_TO_BLOW,70,0,10,10},{DC_A,DS_NAGI,70,0,10,10},{DC_B,DS_ROLL,70,190,10,0}}},
 [DS_TL]    ={166,DK_MOVE,DS_IDLE,0,0,{                                 /* 3851, 3856 */
    {DC_FX,DS_T_C2,50,71,10,10},{DC_FX,DS_TO_C2,72,0,10,10},{DC_X,DS_TO_BLOW,50,0,10,10},{DC_A,DS_NAGI,50,0,10,10},{DC_B,DS_ROLL,50,190,10,0}}},
 [DS_FL]    ={166,DK_MOVE,DS_IDLE,0,0,{                                 /* 4020 */
    {DC_X,DS_T_C2,22,76,30,10},{DC_A,DS_NAGI,22,56,10,20},{DC_B,DS_ROLL,22,147,20,0}}},
 [DS_T_C2]  ={338,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 3953, 4021 */
 [DS_C1L]   ={111,DK_HOLD,DS_R1,0,10,{{DC_A,DS_TACKLE1,0,0,0,10}}},     /* 4028 */
 [DS_R1]    ={102,DK_MOVE,DS_IDLE,0,0,{                                 /* 3958 */
    {DC_XA,DS_TO_RISEK1,48,102,10,10},{DC_A,DS_TO_WIDEN,48,102,0,10},
    {DC_FX,DS_TO_C2,48,102,0,10},{DC_X,DS_TO_BLOW,48,102,0,10},{DC_B,DS_ROLL,54,164,15,0}}},
 [DS_TO_C2] ={320,DK_LINK,DS_C2L,0,10,{{DC_A,DS_TACKLE2,46,0,20,10}}},  /* 3941 */
 [DS_TO_C2S]={323,DK_LINK,DS_C2L,0,10,{{DC_A,DS_TACKLE2,46,0,20,10}}},  /* 3942 */
 [DS_TO_C2W]={322,DK_LINK,DS_C2L,0,10,{{DC_A,DS_TACKLE2,76,0,20,10}}},  /* 3943 */
 [DS_TO_C2T]={321,DK_LINK,DS_C2L,0,10,{{DC_A,DS_TACKLE2,40,0,20,10}}},  /* 3939 */
 [DS_C2L]   ={114,DK_HOLD,DS_R2,0,10,{{DC_A,DS_TACKLE2,0,0,0,10}}},     /* 4031 */
 [DS_R2]    ={105,DK_MOVE,DS_IDLE,0,0,{                                 /* 3935 */
    {DC_XA,DS_TO_RISEK,70,158,0,10},{DC_A,DS_NAGI,70,158,0,10},
    {DC_FX,DS_TO_C3,70,140,0,10},{DC_X,DS_TO_BLOW,70,158,0,10},{DC_B,DS_ROLL,72,190,0,0}}},
 [DS_TO_C3] ={325,DK_LINK,DS_C3L,0,10,{{DC_A,DS_TACKLE2,100,0,30,10}}}, /* 3904 */
 [DS_TO_C3T]={326,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3906 */
 [DS_TO_C3N]={343,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3905 */
 /* 4044: the strong charged slash after an adamant charge, own hit data */
 [DS_R2A]   ={105,DK_MOVE,DS_IDLE,0,0,{
    {DC_XA,DS_TO_RISEK,70,158,0,10},{DC_A,DS_NAGI,70,158,0,10},
    {DC_FX,DS_TO_C3,70,140,0,10},{DC_X,DS_TO_BLOW,70,158,0,10},{DC_B,DS_ROLL,72,190,0,0}}},
 [DS_AD]    ={162,DK_LINK,DS_AD_OUT,0,0,{{0}}},                         /* 4018, 4015 */
 [DS_AD_OUT]={333,DK_LINK,DS_R2A,30,0,{{0}}},                           /* 4013 */
 [DS_AD_C]  ={163,DK_LINK,DS_AD_L,0,10,{{0}}},                          /* 4014 */
 [DS_AD_L]  ={114,DK_HOLD,DS_R2A,0,10,{{DC_A,DS_TACKLE2,0,0,0,10}}},    /* 4041 */
 [DS_SH_F]  ={147,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,98,0,20,0},{DC_X,DS_IDLE,98,0,0,0},{DC_A,DS_IDLE,98,0,0,0}}}, /* 3861 */
 [DS_SH_L]  ={148,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,95,0,20,0},{DC_X,DS_IDLE,95,0,0,0},{DC_A,DS_IDLE,95,0,0,0}}}, /* 3866 */
 [DS_SH_R]  ={149,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,95,0,20,0},{DC_X,DS_IDLE,95,0,0,0},{DC_A,DS_IDLE,95,0,0,0}}}, /* 3867 */
 [DS_SH_B]  ={150,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,98,0,20,0},{DC_X,DS_IDLE,98,0,0,0},{DC_A,DS_IDLE,98,0,0,0}}}, /* 3868 */
 [DS_BK]    ={191,DK_MOVE,DS_IDLE,0,0,{                                 /* 4226; the way on: dr_map() */
    {DC_XA,DS_TO_RISE,95,0,20,10},{DC_X,DS_C1,95,0,20,10},{DC_A,DS_TO_WIDE,95,0,20,10},{DC_B,DS_ROLL,100,0,20,0}}},
 [DS_V2_W]  ={392,DK_LINK,DS_V2,32,0,{{0}}},                            /* 4145 */
 [DS_BK_S]  ={186,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 4229 */
 [DS_BK_T]  ={187,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 4231 */
 [DS_BK_G]  ={188,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 4233 */
 [DS_BK_C2] ={387,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 3955 */
 [DS_BK_C3] ={388,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3915 */
 [DS_BK_RG] ={389,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 4009 */
 [DS_ST]    ={192,DK_LINK,DS_ST_L,0,10,{{0}}},                          /* 4207 */
 [DS_ST_B]  ={368,DK_LINK,DS_ST_L,0,0,{{0}}},                           /* 4215 */
 [DS_ST_C1] ={373,DK_LINK,DS_ST_L,0,10,{{0}}},                          /* 4210 */
 [DS_ST_C2] ={374,DK_LINK,DS_ST_L,0,10,{{0}}},                          /* 4211 */
 [DS_ST_C3] ={375,DK_LINK,DS_ST_L,0,10,{{0}}},                          /* 4212 */
 [DS_ST_RG] ={376,DK_LINK,DS_ST_L,0,10,{{0}}},                          /* 4213 */
 [DS_ST_L]  ={193,DK_LINK,DS_ST_END,0,10,{{0}}},                        /* 4208, 51 frames */
 [DS_ST_END]={194,DK_MOVE,DS_IDLE,0,0,{                                 /* 4198 */
    {DC_XA,DS_TO_RISE,40,0,20,10},{DC_X,DS_ST_X,40,0,20,10},{DC_A,DS_TO_WIDE,40,0,20,10},{DC_B,DS_ROLL,40,0,20,0}}},
 [DS_ST_OK] ={190,DK_MOVE,DS_IDLE,0,0,{                                 /* 4199 */
    {DC_XA,DS_TO_RISE,40,0,20,10},{DC_X,DS_ST_XJ,30,0,20,10},{DC_A,DS_TO_WIDE,40,0,20,10},{DC_B,DS_ROLL,75,0,20,0}}},
 [DS_ST_X]  ={101,DK_LINK,DS_C1L,0,10,{{0}}},                           /* 3981 */
 [DS_ST_XJ] ={377,DK_LINK,DS_C1L,0,10,{{0}}},                           /* 3982 */
 [DS_ST_XL] ={101,DK_LINK,DS_C1L,0,10,{{0}}},                           /* 3987 */
 [DS_ST_T]  ={346,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3909 */
 [DS_ST_G]  ={347,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 4006 */
 [DS_ST_TL] ={388,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3914 */
 [DS_ST_GL] ={389,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 4008 */
 [DS_SW3_S] ={371,DK_LINK,DS_SW3N,37,0,{{0}}},                          /* 4174 */
 [DS_RS3_S] ={372,DK_LINK,DS_RS3,33,0,{{0}}},                           /* 4194 */
 [DS_C3L]   ={118,DK_HOLD,DS_R3,0,10,{{DC_A,DS_TACKLE2,0,0,0,10}}},     /* 4034 */
 [DS_R3]    ={117,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,170,0,0,0}}},      /* 3899-3902 */
 [DS_TO_BLOW]={317,DK_LINK,DS_BLOW,34,5,{{0}}},                         /* 3923 */
 [DS_BLOW]  ={123,DK_MOVE,DS_IDLE,0,0,{                                 /* 3922 */
    {DC_XA,DS_TO_RISEK,56,80,0,10},{DC_A,DS_TO_WIDEK,56,80,0,10},
    {DC_X,DS_TO_C2,56,80,0,10},{DC_B,DS_ROLL,56,122,0,0}}},
 [DS_TO_WIDE]={308,DK_LINK,DS_WIDE,20,6,{{0}}},                         /* 3967 */
 [DS_WIDE]  ={106,DK_MOVE,DS_IDLE,0,0,{                                 /* 3964 */
    {DC_XA,DS_TO_RISE,78,104,25,10},{DC_A,DS_TACKLE1,90,104,20,10},
    {DC_X,DS_WIDE_C1,78,104,20,10},{DC_B,DS_ROLL,86,0,0,0}}},
 [DS_WIDE_X]={309,DK_LINK,DS_WIDE,44,2,{{0}}},                          /* 3968 */
 [DS_TO_WIDEN]={310,DK_LINK,DS_WIDE,26,2,{{0}}},                        /* 3969 */
 [DS_TO_WIDEK]={309,DK_LINK,DS_WIDEK,44,2,{{0}}},                       /* 3930 */
 [DS_TO_WIDEK2]={311,DK_LINK,DS_WIDEK,30,0,{{0}}},                      /* 3929 */
 [DS_WIDEK] ={106,DK_MOVE,DS_IDLE,0,0,{                                 /* 3927 */
    {DC_XA,DS_TO_RISEK,80,104,8,10},{DC_X,DS_TO_C2S,80,104,8,10},{DC_A,DS_TACKLE2,80,104,8,10},
    {DC_B,DS_ROLL,78,192,0,0}}},
 [DS_NAGI]  ={107,DK_MOVE,DS_IDLE,0,0,{                                 /* 3931 */
    {DC_X,DS_TO_C3N,112,162,50,40},{DC_B,DS_ROLL,152,224,0,0},
    {DC_A,DS_TO_WIDEK2,152,174,0,10}}},
 [DS_TO_RISE]={314,DK_LINK,DS_RISE,66,0,{{0}}},                         /* 3962 */
 [DS_RISE]  ={109,DK_MOVE,DS_IDLE,0,0,{                                 /* 3961 */
    {DC_X,DS_RISE_C1,122,192,8,10},{DC_A,DS_WIDE_X,122,192,8,10},{DC_B,DS_ROLL,122,0,0,0}}},
 [DS_TO_RISEK]={314,DK_LINK,DS_RISEK,66,0,{{0}}},                       /* 3926 */
 [DS_TO_RISEK1]={313,DK_LINK,DS_RISE,64,2,{{0}}},                       /* 3963 */
 [DS_RISEK] ={109,DK_MOVE,DS_IDLE,0,0,{                                 /* 3925 */
    {DC_X,DS_TO_C2W,116,192,0,10},{DC_A,DS_TO_WIDEK,116,192,0,10},{DC_B,DS_ROLL,122,0,0,0}}},
 [DS_WIDE_C1]={304,DK_LINK,DS_C1L,0,0,{{0}}},                           /* 3979 */
 [DS_RISE_C1]={303,DK_LINK,DS_C1L,0,10,{{0}}},                          /* 3978 */
 [DS_TACKLE1]={121,DK_MOVE,DS_IDLE,0,0,{                                /* 3920 */
    {DC_X,DS_TO_C2T,46,90,10,10},{DC_A,DS_STAMP,46,90,10,10},{DC_B,DS_ROLL,60,156,0,0}}},
 [DS_TACKLE2]={121,DK_MOVE,DS_IDLE,0,0,{                                /* 3916 */
    {DC_X,DS_TO_C3T,46,90,10,10},{DC_A,DS_STAMP,46,90,10,10},{DC_B,DS_ROLL,60,156,0,0}}},
 [DS_TO_TACKLE]={318,DK_LINK,DS_TACKLE1,16,0,{{0}}},                     /* 3921 */
 [DS_STAMP] ={122,DK_MOVE,DS_IDLE,0,0,{                                 /* 3918 / 3888 */
    {DC_X,DS_TO_BLOW,132,0,0,10},{DC_B,DS_ROLL,130,210,0,0}}},
 /* A. The way on with X depends on the guard and is settled in dr_map(). */
 [DS_GT1]   ={146,DK_MOVE,DS_IDLE,0,0,{                                 /* 3893 */
    {DC_X,DS_TO_C2T,100,150,24,10},{DC_A,DS_GT_STAMP,100,150,24,10},{DC_B,DS_ROLL,113,200,0,0}}},
 [DS_GT2]   ={146,DK_MOVE,DS_IDLE,0,0,{                                 /* 3891 */
    {DC_X,DS_TO_C3G,100,150,24,10},{DC_A,DS_GT_STAMP,100,150,24,10},{DC_B,DS_ROLL,113,200,0,0}}},
 [DS_GT_ROLL]={340,DK_LINK,DS_GT1,60,0,{{0}}},                          /* 3895 */
 [DS_GT_WIDE]={328,DK_LINK,DS_GT1,59,0,{{0}}},                          /* 3898 */
 [DS_GT_STAMP]={329,DK_LINK,DS_STAMP,40,10,{{0}}},                      /* 3919 / 3890 */
 [DS_TO_C2V]={384,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 3949 */
 [DS_TO_C2H]={385,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 3950 */
 [DS_TO_C2R]={386,DK_LINK,DS_C2L,0,10,{{0}}},                           /* 3951 */
 [DS_TO_C3G]={335,DK_LINK,DS_C3L,0,10,{{0}}},                           /* 3907 */
 /* B */
 [DS_RG_2]  ={332,DK_LINK,DS_RG_L,0,10,{{DC_A,DS_TACKLE2,106,0,30,10}}}, /* 3996 */
 [DS_RG_N]  ={344,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 3997 */
 [DS_RG_T]  ={336,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 3998 */
 [DS_RG_G]  ={337,DK_LINK,DS_RG_L,0,10,{{0}}},                          /* 3999 */
 [DS_RG_L]  ={155,DK_HOLD,DS_RG,0,10,{{DC_A,DS_TACKLE2,0,0,0,10}}},     /* 4037 */
 [DS_RG_L2] ={158,DK_HOLD,DS_RG,0,10,{{DC_A,DS_TACKLE2,0,0,0,10}}},     /* 4038 */
 [DS_RG_BACK]={339,DK_LINK,DS_RG,22,0,{{0}}},                           /* 4011 */
 [DS_RG]    ={161,DK_MOVE,DS_IDLE,0,0,{{DC_B,DS_ROLL,120,0,0,0}}},      /* 4010 */
 /* R12 */
 [DS_WC]    ={139,DK_LINK,DS_WCL,0,10,{{0}}},                           /* 4054, 4056, 4057 */
 [DS_WCL]   ={140,DK_LINK,DS_WCL,0,10,{{0}}},                           /* 4053 */
 [DS_WR]    ={137,DK_LINK,DS_WRL,0,10,{{0}}},                           /* 3877 */
 [DS_WRL]   ={138,DK_LINK,DS_WRL,0,10,{{0}}},                           /* 3878 */
 [DS_WL]    ={161,DK_MOVE,DS_IDLE,0,0,{                                 /* 3875, 3882 */
    {DC_X,DS_TO_BLOW,90,210,0,10},{DC_A,DS_NAGI,90,210,0,10},{DC_B,DS_ROLL,110,0,0,0}}},
 [DS_WE]    ={182,DK_MOVE,DS_IDLE,0,0,{                                 /* 3876 */
    {DC_X,DS_WE_X,46,80,0,10},{DC_A,DS_WE_A,46,80,0,10},{DC_B,DS_ROLL,90,0,0,0}}},
 [DS_WE_X]  ={341,DK_LINK,DS_BLOW,34,0,{{0}}},                          /* 3879 */
 [DS_WE_A]  ={342,DK_LINK,DS_NAGI,45,0,{{0}}},                          /* 3880 */
 [DS_SWAP]  ={619,DK_MOVE,DS_IDLE,0,0,{                                 /* 2906 */
    {DC_XA,DS_TO_RISE,70,0,20,10},{DC_X,DS_C1,70,0,20,10},{DC_A,DS_TO_WIDE,70,0,20,10},{DC_B,DS_EV_F,55,0,20,10}}},
#define DR_E_EV { {DC_XA,DS_TO_RISE,70,0,20,10},{DC_X,DS_TACKLE1,60,69,10,10},{DC_X,DS_C1,70,0,20,10}, \
    {DC_A,DS_TO_WIDE,70,0,20,10},{DC_B,DS_ROLL,80,0,20,0}}
 [DS_EV_F]  ={615,DK_MOVE,DS_IDLE,0,0,DR_E_EV},                         /* 2897 */
 [DS_EV_R]  ={616,DK_MOVE,DS_IDLE,0,0,DR_E_EV},                         /* 2898 */
 [DS_EV_L]  ={617,DK_MOVE,DS_IDLE,0,0,DR_E_EV},                         /* 2900 */
 [DS_EV_B]  ={618,DK_MOVE,DS_IDLE,0,0,DR_E_EV},                         /* 2899 */
#define DW_ROW(s,m,next,at) [s]={DW_BASE+m,DK_LINK,next,at,0,{{0}}}
 DW_ROW(DS_D_HM,5,DS_D_FH,0),DW_ROW(DS_D_HS,15,DS_D_FH,0),DW_ROW(DS_D_LM,1,DS_D_FL,0),DW_ROW(DS_D_LS,16,DS_D_FL,0),
 DW_ROW(DS_D_AM,99,DS_D_FA,0),DW_ROW(DS_D_AH,9,DS_D_FU,0),DW_ROW(DS_D_AL,98,DS_D_FD,0),DW_ROW(DS_D_AA,107,DS_D_FA,0),
 DW_ROW(DS_D_FH,6,DS_D_FHL,0),DW_ROW(DS_D_FHL,7,DS_D_FHL,0),DW_ROW(DS_D_FL,2,DS_D_FLL,0),DW_ROW(DS_D_FLL,3,DS_D_FLL,0),
 DW_ROW(DS_D_FA,83,DS_D_FAL,0),DW_ROW(DS_D_FAL,84,DS_D_FAL,0),DW_ROW(DS_D_FU,77,DS_D_FUL,0),DW_ROW(DS_D_FUL,78,DS_D_FUL,0),
 DW_ROW(DS_D_FD,80,DS_D_FDL,0),DW_ROW(DS_D_FDL,81,DS_D_FDL,0),
 DW_ROW(DS_D_HANG,62,DS_D_HANGL,0),DW_ROW(DS_D_HANGL,63,DS_D_HANGL,0),
 DW_ROW(DS_D_OFF,108,DS_D_OFFL,0),DW_ROW(DS_D_OFFL,109,DS_D_OFFL,0),DW_ROW(DS_D_DODGE,20,DS_D_OFFL,0),
 DW_ROW(DS_D_WF,130,DS_D_WF2,0),DW_ROW(DS_D_WF2,131,DS_D_WFL,0),DW_ROW(DS_D_WFL,55,DS_D_WFL,0),
 DW_ROW(DS_D_L70,70,DS_IDLE,0),DW_ROW(DS_D_L71,71,DS_IDLE,0),DW_ROW(DS_D_L72,72,DS_IDLE,0),DW_ROW(DS_D_L73,73,DS_IDLE,0),
 DW_ROW(DS_D_L74,74,DS_IDLE,0),DW_ROW(DS_D_L8,8,DS_IDLE,0),DW_ROW(DS_D_L4,4,DS_IDLE,0),
 DW_ROW(DS_D_SW,250,DS_IDLE,0),DW_ROW(DS_D_SWR,251,DS_D_SW,41),
 /* D. Entry frames are the node's own, except 29, 33, 41 and 49 (Rise: 34,
  * 37, 40, 50): there our clip ends exactly on the pose of that frame. */
 [DS_V1D]   ={366,DK_LINK,DS_V1,100,0,{                                 /* 3993 / 4133 */
    {DC_XA,DS_RS2_A,74,0,30,10},{DC_X,DS_V2_A,74,0,30,10},{DC_A,DS_SW2_A,74,0,30,10},{DC_B,DS_ROLL,74,0,20,0}}},
 [DS_V1]    ={195,DK_MOVE,DS_IDLE,0,0,{                                 /* 4132 / 4135 */
    {DC_XA,DS_RS2_A,74,126,30,10},{DC_X,DS_V2_A,74,126,30,10},{DC_A,DS_SW2_A,74,126,30,10},
    DR_AGAIN(185,20,10,10,10),{DC_B,DS_ROLL,90,0,20,0}}},
 [DS_SW1_IN]={354,DK_LINK,DS_SW1,18,0,{{0}}},                           /* 4129 */
 [DS_SW1]   ={198,DK_MOVE,DS_IDLE,0,0,{                                 /* 4128 */
    {DC_XA,DS_RS2,75,150,20,10},{DC_X,DS_V2,75,150,20,10},{DC_A,DS_SW2_B,75,150,20,10},
    DR_AGAIN(190,40,20,10,10),{DC_B,DS_ROLL,85,0,20,0}}},
 [DS_RS1_IN]={355,DK_LINK,DS_RS1,46,0,{{0}}},                           /* 4177 */
 [DS_RS1]   ={201,DK_MOVE,DS_IDLE,0,0,{                                 /* 4176 */
    {DC_XA,DS_RS2_B,80,145,35,10},{DC_X,DS_V2_B,80,145,30,10},{DC_A,DS_SW2_C,80,145,30,10},
    DR_AGAIN(165,20,10,10,10),{DC_B,DS_ROLL,90,0,20,0}}},
 [DS_V2_A]  ={378,DK_LINK,DS_V2,32,0,{{0}}},                            /* 4144 */
 [DS_V2_B]  ={360,DK_LINK,DS_V2N,41,0,{{0}}},                           /* 4142 */
 [DS_V2]    ={196,DK_MOVE,DS_IDLE,0,0,DR_E_V2},                         /* 4141 */
 [DS_V2N]   ={196,DK_MOVE,DS_IDLE,0,0,DR_E_V2},                         /* 4143 */
 [DS_SW2_A] ={348,DK_LINK,DS_SW2,29,0,{{0}}},                           /* 4161 */
 [DS_SW2_B] ={380,DK_LINK,DS_SW2,31,0,{{0}}},                           /* 4162 */
 [DS_SW2_C] ={199,DK_MOVE,DS_IDLE,0,0,DR_E_SW2},                        /* 4160, hits from 34 on */
 [DS_SW2_D] ={393,DK_LINK,DS_SW2,30,0,{{0}}},                           /* 4163 */
 [DS_SW2]   ={199,DK_MOVE,DS_IDLE,0,0,DR_E_SW2},                        /* 4159 */
 [DS_RS2_A] ={349,DK_LINK,DS_RS2N,38,0,{{0}}},                          /* 4181 */
 [DS_RS2_B] ={382,DK_LINK,DS_RS2,32,0,{{0}}},                           /* 4183 */
 [DS_RS2_D] ={394,DK_LINK,DS_RS2,38,0,{{0}}},                           /* 4184 */
 [DS_RS2]   ={202,DK_MOVE,DS_IDLE,0,0,DR_E_RS2},                        /* 4180 */
 [DS_RS2N]  ={202,DK_MOVE,DS_IDLE,0,0,DR_E_RS2},                        /* 4182 */
 [DS_V3_A]  ={379,DK_LINK,DS_V3,68,0,{{0}}},                            /* 4149 */
 [DS_V3_B]  ={362,DK_LINK,DS_V3,68,0,{{0}}},                            /* 4156, 4155 */
 [DS_V3_D]  ={395,DK_LINK,DS_V3,30,0,{{0}}},                            /* 4157 */
 [DS_V3]    ={197,DK_MOVE,DS_IDLE,0,0,{                                 /* 4146 */
    {DC_FX,DS_TO_C2V,132,190,30,10},DR_AGAIN(190,20,20,20,10),{DC_B,DS_ROLL,135,0,20,0}}},
 [DS_SW3_B] ={381,DK_LINK,DS_SW3N,34,0,{{0}}},                          /* 4168 */
 [DS_SW3_C] ={363,DK_LINK,DS_SW3N,33,0,{{0}}},                          /* 4172 */
 [DS_SW3_D] ={396,DK_LINK,DS_SW3_B,47,0,{{0}}},                         /* 4173 */
 [DS_SW3]   ={200,DK_MOVE,DS_IDLE,0,0,DR_E_SW3},                        /* 4166 */
 [DS_SW3N]  ={200,DK_MOVE,DS_IDLE,0,0,DR_E_SW3},                        /* 4167 / 4171 */
 [DS_RS3_A] ={351,DK_LINK,DS_RS3,60,0,{{0}}},                           /* 4191 */
 [DS_RS3_B] ={383,DK_LINK,DS_RS3,49,0,{{0}}},                           /* 4192 */
 [DS_RS3_D] ={397,DK_LINK,DS_RS3,30,0,{{0}}},                           /* 4193 */
 [DS_RS3]   ={203,DK_MOVE,DS_IDLE,0,0,{                                 /* 4187 / 4189 */
    {DC_FX,DS_TO_C2R,120,170,30,15},DR_AGAIN(185,20,20,20,10),{DC_B,DS_ROLL,135,0,20,0}}},
};
/* native attack entries that are taken over: X, sheathed X, A, X+A
 * (request log, build/logs: held=1000/2000/3000) */
static unsigned dr_entry(Word n){
    return n==19||n==20?DS_C1:n==0?DS_TO_WIDE:n==1?DS_TO_RISE:DS_IDLE;
}

/* Rise clips that are GU's own animations: GU slot of the same clip. The
 * others (103 104 111 114 118 117 121 122 304 308 318 320-322 325 326 343) have
 * no counterpart; feel.inc gives those their sounds and effects. */
static const struct { uint16_t mot; uint8_t slot; } dr_same[]={
    {102,128},{105,135},{106,106},{107,141},{109,107},{123,132},{303,120},{309,121},
    {310,117},{311,142},{313,116},{314,119},{317,110},{323,112}
};
static unsigned dr_native_slot(unsigned mot){
    for(unsigned i=0;i<sizeof dr_same/sizeof *dr_same;i++)if(dr_same[i].mot==mot)return dr_same[i].slot;
    return 0;
}

static Call dr_orig;
static Patch dr_patch;
static struct {
    Word owner,action,prev,wait,cmd;
    unsigned state,ticks,start,after,alias_i,chord,leave,age,level;
    bool glow,entered,kept,guarded;
    int turned;                  /* by the stick in this charge */
    float age_ok;                /* frame of the blocked-hit motion */
    uint16_t yaw;                /* heading at the start of the turn-around */
    unsigned back;               /* what the leap back came from: 2, 3 = that charge is next, at the same level */
    unsigned count;              /* GreatSwordSetAttackCount: step of the combo, stays until the next one that sets it */
    bool held,swift;             /* charge taken over by a leap back; strong charge out of the surge combo */
    unsigned zl,want,wait_wire;  /* silkbind input */
    bool parried,kept_charge,full,boost;
    bool hunt,lever,asked;       /* air.inc: after the Hunting Edge; stick at the spring; frame 30 seen */
    unsigned rage;               /* damage taken in the rage slash charge */
    float charge;
    uint16_t turn_yaw;           /* heading when the clip began that carries the hunter round */
    uint8_t rush;                /* Adamant: the stick on frame 40: 1 pushed, 2 not */
    int veer,veered;             /* sheathe: from the clip's way to the stick's, and how much is done */
} dr;
static unsigned dr_tried,dr_logs,dr_beats,dr_keys;
static unsigned dr_roll_a,dr_roll_wait,dr_late;
static Word dr_fresh; /* entry action + 1 whose native phase 0 ran on the last tick */
static const uint8_t dr_alias[2]={8,10};

static bool dr_raging(unsigned s){
    return (s>=DS_RG_2&&s<=DS_RG_L2)||s==DS_BK_G||s==DS_BK_RG||s==DS_ST_G||s==DS_ST_GL;
}
static bool dr_stance(unsigned s){return s>=DS_ST&&s<=DS_ST_L;}
static bool dr_sheathing(unsigned s){return s>=DS_SH_F&&s<=DS_SH_B;}
static bool dr_guarding(unsigned s){return s>=DS_GT1&&s<=DS_GT_WIDE;}
static bool dr_silk(unsigned s){return (s>=DS_AD&&s<=DS_ST_B)||s==DS_HE;}
static bool dr_charging(unsigned s){
    if(s==DS_WC||s==DS_WCL||s==DS_AC||s==DS_ACL||s==DS_TC||s==DS_TCL||s==DS_T_C2)return true;
    if((s>=DS_TO_C2V&&s<=DS_RG_L2)||(s>=DS_BK_S&&s<=DS_ST_GL))return true;
    return (s>=DS_C1&&s<=DS_C1L)||(s>=DS_TO_C2&&s<=DS_C2L)||(s>=DS_TO_C3&&s<=DS_C3L)||
        s==DS_WIDE_C1||s==DS_RISE_C1;
}

/* SetAttackCount on 290, 285/301, 276/295 and 4119-4127 */
static unsigned dr_step(unsigned s){
    if((s>=DS_C1&&s<=DS_R1)||(s>=DS_V1D&&s<=DS_RS1))return 1;
    if(s==DS_C2L||s==DS_AD_L||s==DS_R2||s==DS_R2A||(s>=DS_V2_A&&s<=DS_RS2N))return 2;
    if(s==DS_C3L||s==DS_R3||s==DS_RG_L||s==DS_RG_L2||s==DS_RG||(s>=DS_V3_A&&s<=DS_RS3))return 3;
    return 0;
}
/* leaps out of a charge that is being held: 4229, 4231, 4233 */
static bool dr_leap_hold(unsigned s){return s>=DS_BK_S&&s<=DS_BK_G;}
static bool dr_stick(void){return dr.owner&&H(dr.owner,DR_STICK)>=50;}

/* Switch skills (ConditionIsReplaceAttackTypeA/B/D in GreatSword.motfsm2). The
 * table above holds the standard moves; a chosen skill exchanges the target. */
static unsigned dr_map(unsigned from,unsigned to){
    bool rage=(skills&SK_RAGE)!=0,surge=(skills&SK_SURGE)!=0;
    if(from==DS_BK){                                    /* 4236-4238, 4247, 4249 */
        unsigned n=surge?dr.count:0;
        if(to==DS_C1&&dr.back==2)return DS_BK_C2;
        if(to==DS_C1&&dr.back==3)return rage?DS_BK_RG:DS_BK_C3;
        if(to==DS_C1&&n==3&&dr_stick())return DS_BK_C2;             /* 4235 -> 3952 */
        if(n==1||n==2)return to==DS_C1?(n==1?DS_V2_W:DS_V3_D):to==DS_TO_WIDE?(n==1?DS_SW2_D:DS_SW3_D):
            to==DS_TO_RISE?(n==1?DS_RS2_D:DS_RS3_D):to;
        from=DS_IDLE;
    }else if(from==DS_ST_OK){                           /* 4200, 4220, 4224, 4225 */
        bool late=dr.age_ok>=70.f;
        if(to==DS_ST_XJ&&dr.kept_charge)return rage?(late?DS_ST_GL:DS_ST_G):late?DS_ST_TL:DS_ST_T;
        if(surge&&to==DS_ST_XJ&&dr.age_ok<50.f)return DS_V3_E;
        if(surge)return to==DS_ST_XJ?DS_V3_D:to==DS_TO_WIDE?DS_SW3_S:to==DS_TO_RISE?DS_RS3_S:to;
        return to==DS_ST_XJ&&late?DS_ST_XL:to;
    }else if(surge&&to==DS_C1&&from>=DS_EV_F&&from<=DS_EV_B&&dr.age_ok<91.f&&dr_stick())
        return from==DS_EV_B?DS_V1R:DS_V1E;                 /* 2897-2900: 70-90 */
    else if(from==DS_LS||from==DS_SWAP||(from>=DS_EV_F&&from<=DS_EV_B))from=DS_IDLE;                 /* 317-319 */
    else if(from==DS_AL&&!dr.hunt){if(to==DS_TO_C2)to=DS_TO_BLOW;}      /* 3873 has no stick+X */
    else if(from==DS_ST_END){
        if(to==DS_ST_X&&surge)return DS_V1;
        from=DS_IDLE;
    }
    if(surge){
        if(from==DS_IDLE)to=to==DS_C1?DS_V1:to==DS_TO_WIDE?DS_SW1_IN:to==DS_TO_RISE?DS_RS1_IN:to;
        else if((from==DS_R2||from==DS_R2A)&&to==DS_TO_RISEK)to=DS_RS2_D;
        else if(from==DS_NAGI&&to==DS_TO_WIDEK2)to=DS_SW2_D;
        else if(from==DS_BLOW)to=to==DS_TO_RISEK?DS_RS1_IN:to==DS_TO_WIDEK?DS_SW1_IN:to;
    }
    if(skills&SK_GUARD)switch(to){
        case DS_TACKLE1:to=from==DS_WIDE?DS_GT_WIDE:DS_GT1;break;
        case DS_TACKLE2:to=DS_GT2;break;
        case DS_TO_TACKLE:to=DS_GT_ROLL;break;
    }
    if(from==DS_GT1&&to==DS_TO_C2T&&dr.guarded)to=DS_TO_C3G;       /* 3896 */
    if(skills&SK_RAGE)switch(to){
        case DS_TO_C3:to=DS_RG_2;break;
        case DS_TO_C3N:to=DS_RG_N;break;
        case DS_TO_C3T:to=DS_RG_T;break;
        case DS_TO_C3G:to=DS_RG_G;break;
    }
    return to;
}

#include "flight.inc"
/* The charge light is GU's own: its charge handler drives these same calls. */
static void dr_glow(Word a,bool on){
    if(dr.glow==on)return;
    dr.glow=on;
    if(!on&&dr_beats<400)
        forge_log(1,"[gs] charge light off level=%u time=%u act=%u",B(a,DR_CH_LEVEL)&7,(unsigned)F(a,DR_CH_TIME),H(a,BR_ACTION));
    if(on){
        call(DR_CH_RESET,a,0,0,0);
        call(DR_CH_GLOW,a,1,0,0);
        ((Word (*)(Word,Word,Word,Word,Word))(uintptr_t)(base+DR_CH_FLASH))(a,0,0,a+DR_CH_AT,1);
    }else call(DR_CH_GLOW,a,0,0,0);
}

static void dr_drop(Word a,const char *why){
    if(a&&dr.state==DS_D_L74)F(a,DR_RATE)=F(a,DR_RATE2)=1.f;
    dr.boost=dr.parried=dr.full=false;dr.want=0;
    if(dr_logs<500){
        dr_logs++;
        forge_log(1,"[gs] release why=%s state=%u g=%u act=%u mv=%x clk=%u",why,dr.state,
            a?H(a,BR_GROUP):0,a?H(a,BR_ACTION):0,a?H(a,BR_MOTION):0,
            a?(unsigned)(F(a,BR_CLOCK)*100.f):0);
    }
    if(a)dr_glow(a,false);
    if(a&&fly.on)af_log(a,why);
    af_end(a,false,a&&H(a,BR_GROUP)==1);
    gh_end(a);
    fe_end();
    dr.glow=false;
    dr_on=false;dr_mot=0;dr.state=DS_IDLE;dr.leave=0;
}

/* Hand the hunter back through GU's own request path. */
static void dr_exit(Word a,Word n,const char *why){
    call(DR_REQUEST,a,1,n,0);
    if(H(a,BR_GROUP)!=16){dr_drop(a,why);return;}
    /* refused this tick: stay owner and ask again, never run a half-done
     * native action */
    if(!dr.leave)forge_log(2,"[gs] exit refused n=%u why=%s",n,why);
    dr.leave=1;
}

static bool dr_bind(Word a,unsigned state,unsigned start,unsigned blend){
    unsigned mot=dr_states[state].mot,slot=mot_slot(mot),phys=slot;
    Word res=U(a,BR_BANK_RES),bank=res?U(res,BR_BANK):0;
    Word clip=bank&&slot&&H(bank,6)>slot?U(bank,8+slot*4):0;
    if(!clip||!fl_orig){
        forge_log(2,"[gs] missing clip state=%u mot=%u slot=%u",state,mot,slot);
        return false;
    }
    sw_restore(a);
    unsigned gu=dr_native_slot(mot);
    if(gu&&sw_put(a,BR_BANK_RES,gu,clip,false))phys=gu;
    else if(slot>=256){
        phys=dr_alias[dr.alias_i];
        dr.alias_i^=1;
        U(bank,8+phys*4)=clip;
    }
    unsigned from=dr.state;
    if(!gh_keep(a))gh_end(a);
    fl_orig(a,0,5000+phys,blend?DR_FLAGS:0,(float)blend,(float)start,1.f);
    F(a,DR_RATE)=F(a,DR_RATE2)=1.f;
    dr.state=state;dr.ticks=0;dr.start=start;dr.kept=false;
    dr.turn_yaw=H(a,DR_YAW);
    dr_mot=mot;dr_phys=phys;
    fl_mot=mot;fl_id=0x500+phys;    /* the sword stays placed until the next bind */
    fe_begin(mot,start,phys==gu);
    if(dr_logs<500){
        dr_logs++;
        forge_log(1,"[gs] state %u->%u mot=%u slot=%u phys=%u start=%u charge=%u mv=%x held=%x",
            from,state,mot,slot,phys,start,(unsigned)dr.charge,H(a,BR_MOTION),pad_held());
    }
    return H(a,BR_MOTION)==0x500+phys;
}

/* These clips turn the hunter on the root (TURNS in tools/r12/build_wire.py). GU leaves a root turn out
 * of the heading, so the heading follows it frame by frame, as apply_root_turn in
 * the references. last = the clip is being left. */
static void dr_root_turn(Word a,float f){
    for(unsigned i=0;i<sizeof turn_rows/sizeof *turn_rows;i++){
        if(turn_rows[i].mot!=dr_mot)continue;
        const int32_t *v=turn_values+turn_rows[i].at;
        unsigned last=turn_rows[i].count-1u,k=f>0.f?(unsigned)f:0;
        int turn=k>=last?v[last]:v[k]+(int)((float)(v[k+1]-v[k])*(f>0.f?f-(float)k:0.f));
        H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(dr.turn_yaw+turn);
    }
}
/* Adamant Charged Slash: 4018 goes on in 4012 when the stick is pushed on frame 40
 * (4016, ConditionStick), else in 4017. 4012 adds AccelSetFrame z .1, metres a
 * frame, from frame 40 until its clip ends. Moved as in the long sword project's
 * running.inc (scale_dash_root): on the position, GU's collision follows. */
static void dr_rush(Word a,float f){
    if(dr.state!=DS_AD||f<40.f){dr.rush=0;return;}
    if(!dr.rush){
        dr.rush=H(a,DR_STICK)>=50?1:2;
        forge_log(1,"[gs] rush=%u stick=%u",dr.rush==1,H(a,DR_STICK));
    }
    float step=F(a,0x1c);
    if(dr.rush!=1||!(step>0.f&&step<=6.f))return;
    float turn=(float)H(a,DR_YAW)/65536.f;
    F(a,BR_POS_X)+=wb_sine(turn)*10.f*step;
    F(a,BR_POS_Z)+=wb_sine(turn+.25f)*10.f*step;
}
static void dr_steer(Word a){
    if(H(a,DR_STICK)<50)return;
    Word before=U(a,DR_WANT);
    call(DR_INTENT,a,0,0,0);
    int diff=(int16_t)(uint16_t)(H(a,DR_WANT)-H(a,DR_YAW));
    U(a,DR_WANT)=before;
    if(diff>DR_TURN)diff=DR_TURN;
    if(diff<-DR_TURN)diff=-DR_TURN;
    H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(H(a,DR_YAW)+diff);
}

/* While charging the left stick turns the hunter: PlayerFsm2ActionGreatSword-
 * SetAngleForLever on the charge nodes (3975, 3983, 3910, ...), _Spd 0.01 and
 * _MaxAng pi/2. Read as radians per frame and at most 90 degrees per charge. */
static void dr_charge_turn(Word a){
    if(H(a,DR_STICK)<50)return;
    float step=F(a,0x1c);
    int most=(int)(104.f*(step>0.f&&step<=6.f?step:1.f));
    Word before=U(a,DR_WANT);
    call(DR_INTENT,a,0,0,0);
    int diff=(int16_t)(uint16_t)(H(a,DR_WANT)-H(a,DR_YAW));
    U(a,DR_WANT)=before;
    if(diff>most)diff=most;
    if(diff<-most)diff=-most;
    if(dr.turned+diff>DR_AIM_MAX)diff=DR_AIM_MAX-dr.turned;
    if(dr.turned+diff<-DR_AIM_MAX)diff=-DR_AIM_MAX-dr.turned;
    dr.turned+=diff;
    H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(H(a,DR_YAW)+diff);
}

/* PlayerUserDataGreatSword Blocking...AtkRate / ElemAtkRate, percent */
static unsigned dr_attack_rate(unsigned s){
    switch(s){
        case DS_R1:return 125<<8|120;
        case DS_R2:case DS_R2A:return 120<<8|120;
        case DS_R3:return 135<<8|130;
        case DS_RG:return 130<<8|125;
        case DS_V3:case DS_SW3N:case DS_RS3:return 125<<8|130;
        default:return 0;
    }
}

/* stick against the way the hunter faces */
static bool dr_backwards(Word a){
    if(H(a,DR_STICK)<50)return false;
    Word before=U(a,DR_WANT);
    call(DR_INTENT,a,0,0,0);
    int diff=(int16_t)(uint16_t)(H(a,DR_WANT)-H(a,DR_YAW));
    U(a,DR_WANT)=before;
    return diff>DR_BACK||diff<-DR_BACK;
}

/* A blocked hit grants the full charge (3983/3910: AddTameTimeFromBlocking in
 * place of AddTameTime). GU's charge routine works the level out from the timer
 * and flashes when the level goes up, so the timer is wound forward until it
 * says 3. Bits 3-5 are the level already flashed: only the last one shows. */
static void dr_charge_to(Word a,unsigned level){
    B(a,DR_CH_LEVEL)=(uint8_t)((B(a,DR_CH_LEVEL)&~0x3f)|((level-1)<<3));       /* level 0, the one before flashed */
    for(unsigned t=0;t<=DR_CHARGE_MAX&&(B(a,DR_CH_LEVEL)&7)<level;t+=2){
        F(a,DR_CH_TIME)=(float)t;
        call(DR_CH_TICK,a,0,0,0);
    }
    forge_log(1,"[gs] charge granted level=%u time=%u",B(a,DR_CH_LEVEL)&7,(unsigned)F(a,DR_CH_TIME));
    if((B(a,DR_CH_LEVEL)&7)!=level)B(a,DR_CH_LEVEL)=(uint8_t)((B(a,DR_CH_LEVEL)&~7)|level);
}

static void dr_go(Word a,unsigned to,unsigned start,unsigned blend,bool aim){
    unsigned from=dr.state;
    dr.age_ok=F(a,BR_CLOCK);
    dr_root_turn(a,dr.age_ok);
    to=dr_map(from,to);
    if(from==DS_ST_B&&(to==DS_ST_L||(to==DS_ST_OK&&dr.age_ok>=25.f)))
        H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(H(a,DR_YAW)+0x8000);    /* 368 turns in the pose only */
    if(from==DS_SW1&&to==DS_RS2)start=10;       /* 4128 -> 4180 */
    if((from==DS_RG_L||from==DS_RG_L2)&&to==DS_RG&&dr_backwards(a)){
        to=DS_RG_BACK;aim=false;
    }
    if(from==DS_RG_BACK&&to==DS_RG){
        /* The clip turns by half a circle on its root. Whether GU has carried
         * that over to the heading is read from the heading itself. */
        int turned=(int16_t)(uint16_t)(H(a,DR_YAW)-dr.yaw);
        bool add=turned<0x4000&&turned>-0x4000;
        if(add)H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(H(a,DR_YAW)+0x8000);
        forge_log(1,"[gs] turned=%d added=%u",turned,add);
    }
    if(to==DS_IDLE){dr_exit(a,0,"end");return;}
    if(to==DS_ROLL){
        /* GU's roll (0x2cf8a4) goes the way the hunter faces; who asks for it turns him first */
        if(H(a,DR_STICK)>=50){call(DR_INTENT,a,0,0,0);H(a,DR_YAW)=H(a,DR_WANT);}
        dr_exit(a,6,"roll");
        return;
    }
    if(aim)dr_steer(a);
    /* The level is GU's, the one its flashes show (over-charging drops it back
     * to 2, as Rise's _LvOverDown does). It stays with the moves that follow
     * out of the same charge: tackle, strong wide slash, stamp. */
    if(dr_charging(dr.state)){
        dr.level=B(a,DR_CH_LEVEL)&7;
        if(dr.level>3)dr.level=3;
    }else if(to==DS_AD||to==DS_TO_BLOW||(to>=DS_TO_WIDE&&to<=DS_WIDEK)||(to>=DS_TO_RISE&&to<=DS_RISEK)||(to>=DS_V1D&&to<=DS_RS3))dr.level=0;
    /* X after a leap back out of a released charge: GreatSwordResetTameTimeKeepLv
     * (3955, 3915, 4009). The level is there, letting go at once strikes with it. */
    dr.held=from==DS_BK&&dr.back&&to>=DS_BK_C2&&to<=DS_BK_RG;
    dr.swift=(to>=DS_TO_C2V&&to<=DS_TO_C2R)||(to==DS_BK_C2&&!dr.held)||(to==DS_C2L&&dr.swift);
    if(dr_leap_hold(to))dr.turned=0;
    if(dr_charging(to)&&!dr_charging(dr.state)){
        /* a blocked hit fills the charge at once (SetTameTime, 3982) */
        dr.full=from==DS_ST_OK;
        dr.turned=0;
        dr.charge=dr.full?(float)DR_CHARGE_MAX-DR_GRANT_HOLD:0.f;
        if(dr.glow)call(DR_CH_RESET,a,0,0,0);
    }
    if(from!=DS_DRAW&&from!=DS_ST_OK&&dr_states[from].kind==DK_MOVE)dr.boost=false;    /* the stance strengthens one attack */
    if(dr_guarding(to)&&!dr_guarding(from))dr.guarded=false;
    if(dr_raging(to)&&!dr_raging(from))dr.rage=0;
    if(to==DS_RG_BACK)dr.yaw=H(a,DR_YAW);
    if(!dr_bind(a,to,start,blend)){dr_exit(a,0,"bind");return;}
    dr_glow(a,dr_charging(to));
    if(dr.full&&from==DS_ST_OK&&dr_charging(to))dr_charge_to(a,3);
    if(dr.held&&dr.level){
        dr_charge_to(a,dr.level);
        dr.charge=F(a,DR_CH_TIME);
    }
    if(dr_step(to))dr.count=dr_step(to);
}

static void dr_unhurt(Word a,float frames);
#include "air.inc"
#include "dash.inc"

/* Turn button edges into one command. X and A wait DR_CHORD ticks for each
 * other so that X+A is not eaten by the first of the two. */
static unsigned dr_command(Word edge,Word held){
    bool charging=dr_charging(dr.state);
    if(charging)edge&=~(Word)PAD_B;
    if(edge&PAD_B){dr.wait=0;return DC_B;}
    Word face=edge&(PAD_X|PAD_A);
    if(face){
        if(!dr.wait)dr.chord=0;
        dr.wait|=face;
    }
    if(!dr.wait)return DC_NONE;
    /* while charging X is already down: A alone is the tackle */
    if(charging){
        Word w=dr.wait;dr.wait=0;
        return w&PAD_A?DC_A:DC_NONE;
    }
    if((dr.wait|(held&(PAD_X|PAD_A)))==(PAD_X|PAD_A)){dr.wait=0;return DC_XA;}
    if(++dr.chord<DR_CHORD)return DC_NONE;
    unsigned c=dr.wait&PAD_A?DC_A:DC_X;
    dr.wait=0;
    return c;
}

/* PlayerUserDataGreatSword _GekkoDamageCharge / _GekkoDamageRate: damage taken
 * while charging -> power. That the first list is damage points is inferred
 * from the field names and the move's description. */
static unsigned dr_rage_power(void){
    unsigned n=dr.rage/5;
    return 100+10*(n>5?5:n);
}

static void dr_hits(Word a,float f){
    unsigned one=GH_COUNT,two=GH_COUNT;
    unsigned rate=dr.boost?dr_attack_rate(dr.state):0;
    gh_boost=dr.state==DS_RG?dr_rage_power():100;
    if(rate)gh_boost=gh_boost*(rate>>8)/100;
    if(wb.buff>0.f)gh_boost=gh_boost*WB_BUFF_RATE/100;
    gh_boost_element=rate?rate&255:100;
    switch(dr.state){
        case DS_R1:one=GH_R1;break;
        case DS_R2:one=GH_R2;break;
        case DS_R2A:one=GH_R2A;break;
        /* the second swing is stronger if the first one landed (3901) */
        case DS_R3:one=GH_R3A;gh_watch(a);two=gh.landed?GH_R3C:GH_R3B;break;
        case DS_BLOW:one=GH_BLOW;break;
        case DS_WIDE:case DS_WIDEK:one=GH_WIDE;break;
        case DS_RISE:case DS_RISEK:one=GH_RISE;break;
        case DS_NAGI:one=GH_NAGI;break;
        case DS_TACKLE1:case DS_TACKLE2:one=GH_TACKLE;break;
        case DS_STAMP:one=GH_STAMP;break;
        case DS_GT1:case DS_GT2:one=GH_GUARD;break;
        case DS_RG:one=GH_RAGE;break;
        case DS_V1D:one=GH_V1D;break;
        case DS_V1:one=GH_V1;break;
        case DS_SW1:one=GH_SW1;break;
        case DS_RS1:one=GH_RS1;break;
        case DS_V2_B:one=GH_V2B;break;
        case DS_V2:one=GH_V2;break;
        case DS_SW2_C:if(f<34.f)return;     /* 4160 has no hit, 4159 takes over at 34 */
        /* fall through */
        case DS_SW2:one=GH_SW2;two=GH_SW2K;break;
        case DS_RS2_A:one=GH_RS2A;break;
        case DS_RS2:one=GH_RS2;break;
        case DS_V3:one=GH_V3;break;
        case DS_SW3_B:one=GH_SW3B;break;
        case DS_SW3_C:one=GH_SW3C;break;
        case DS_SW3:one=GH_SW3A;two=GH_SW3;break;
        case DS_SW3N:one=GH_SW3;break;
        case DS_RS3:one=GH_RS3A;two=GH_RS3;break;
        case DS_HE_J:one=GH_HE1;two=GH_HE2;break;
        case DS_HE_L:one=GH_HE2L;break;
        case DS_AR:one=dr.hunt?GH_AIRH:GH_AIR;break;
        case DS_AL:one=dr.hunt?GH_AIRHL:GH_AIRL;break;
        case DS_TR:one=GH_DIVE;break;
        case DS_TL:one=GH_DIVEL;break;
        case DS_WR:case DS_WRL:one=GH_WIRE;break;
        case DS_WL:one=GH_WIREL;break;
        case DS_FT:one=GH_THRUST;break;
        case DS_FL:one=GH_THRUSTL;break;
        case DS_HE_F:case DS_HE_K:gh_watch(a);return;
        default:return;
    }
    gh_run(a,one,two,dr.level,f);
}

/* Silkbinds. which: 1 = ZL+X, 2 = ZL+A. Returns the state to start, or 0. */
static unsigned dr_wire_state(Word a,unsigned from,unsigned which){
    unsigned hold=from==DS_C1L?1:from==DS_C2L||from==DS_AD_L?2:from==DS_C3L?3:from==DS_RG_L||from==DS_RG_L2?4:0;
    if(from!=DS_IDLE&&!hold&&!dr_wires[from].start)return 0;
    if(which==1){
        if(skills&SK_HUNT)return hold||!af_floor_orig?0:DS_HE;                 /* 298 -> 268 */
        if(!(skills&SK_STANCE))return hold?0:DS_AD;
        if(dr_backwards(a))return DS_ST_B;
        return hold?DS_ST_C1+hold-1:DS_ST;
    }
    if(skills&SK_LEAP)
        return hold==1?DS_BK_S:hold==2?(skills&SK_RAGE?DS_BK_G:DS_BK_T):hold==3?DS_BK_T:hold==4?DS_BK_G:DS_BK;
    if(hold)return 0;
    if(H(a,DR_STICK)<50)return DS_SH_F;
    Word before=U(a,DR_WANT);
    call(DR_INTENT,a,0,0,0);
    int diff=(int16_t)(uint16_t)(H(a,DR_WANT)-H(a,DR_YAW));
    U(a,DR_WANT)=before;
    return diff>0x6000||diff<-0x6000?DS_SH_B:diff>0x2000?DS_SH_L:diff<-0x2000?DS_SH_R:DS_SH_F;
}
static void dr_unhurt(Word a,float frames){
    typedef void (__attribute__((pcs("aapcs-vfp"))) *Unhurt)(Word,Word,float);
    if(U(base+0x2a6760,0)==0xe2800dad)((Unhurt)(uintptr_t)(base+0x2a6760))(a,1,frames);
}
/* The four sheathe clips leave forward, left, right and back. The rest of the way
 * to the stick is turned in while the hunter winds up. */
static void dr_veer(Word a,unsigned to){
    static const uint16_t way[4]={0,0x4000,0xc000,0x8000};
    dr.veered=0;
    dr.veer=H(a,DR_STICK)<50?0:(int16_t)(uint16_t)(dw_intent(a)-H(a,DR_YAW)-way[to-DS_SH_F]);
}
/* the silkbind's motion has been bound: pay for it */
static void dr_wire_begin(Word a,unsigned from,unsigned to){
    bool leap=to==DS_BK||(to>=DS_BK_S&&to<=DS_BK_G),hold=dr_charging(from);
    if(leap){
        /* 4248 and 4250: also from the landings of the aerial slashes and the thrust */
        dr.back=from==DS_R1||from==DS_AL||from==DS_TL||from==DS_WL||from==DS_WE?2:from==DS_R2||from==DS_R2A?3:0;
    }
    if(dr_stance(to))dr.kept_charge=hold;
    if(to==DS_HE)dr.hunt=true;
    if(dr_sheathing(to))dr_veer(a,to);
    if(leap||dr_sheathing(to))dr_unhurt(a,leap?45.f:20.f);
    wb_spend(leap?WB_LEAP:dr_sheathing(to)?WB_SHEATHE:to==DS_AD?WB_ADAMANT:to==DS_HE?WB_HUNT:WB_STANCE,false);
    dr.parried=false;
    forge_log(1,"[wire] silkbind state=%u from=%u skills=%u",to,from,skills);
}
/* ZL with X and A together: the scroll swap, no wirebug */
static bool dr_swap(Word a){
    dr.want=0;dr.cmd=dr.wait=0;
    dr_go(a,DS_SWAP,0,10,false);
    if(dr.state==DS_SWAP&&!dr.leave)dw_began(a,DS_SWAP);
    return true;
}
/* Out of the swap: which way, by the stick; without it to the front (own choice) */
static void dr_evade(Word a){
    unsigned to=DS_EV_F;
    if(H(a,DR_STICK)>=50){
        int diff=(int16_t)(uint16_t)(dw_intent(a)-H(a,DR_YAW));
        to=diff>0x6000||diff<-0x6000?DS_EV_B:diff>0x2000?DS_EV_L:diff<-0x2000?DS_EV_R:DS_EV_F;
        if(to==DS_EV_F)dw_face(a,dw_intent(a));
    }
    dr_go(a,to,0,10,false);
    if(dr.state!=to||dr.leave)return;
    dr_unhurt(a,24.f);
    dw_tire(a);
}
/* While ZL is down X and A belong to the silkbinds. In a charge X is already
 * held, so ZL alone means ZL+X there, a few ticks later than ZL+A. */
static bool dr_wire(Word a,Word held,Word *edge,float f){
    unsigned from=dr.state;
    bool hold=from==DS_C1L||from==DS_C2L||from==DS_AD_L||from==DS_C3L||from==DS_RG_L||from==DS_RG_L2;
    if(!(held&PAD_ZL))dr.zl=0;
    else{
    dr.zl++;
    /* in a charge without a ZL+A silkbind for it A stays the tackle */
    bool tackle=hold&&!(skills&SK_LEAP);
    if((*edge&PAD_A)&&!tackle){dr.want=2;dr.wait_wire=0;}
    else if((*edge&PAD_X)||(hold&&(held&PAD_X)&&dr.zl==DR_ZL_WAIT&&(skills&SK_STANCE))){dr.want=1;dr.wait_wire=0;}
    *edge&=~(Word)(tackle?PAD_X:PAD_X|PAD_A);
    }
    if(!dr.want)return false;
    if(!hold&&dr.wait_wire<=DR_CHORD&&(held&(PAD_X|PAD_A))==(PAD_X|PAD_A))dr.want=3;
    if(++dr.wait_wire>DR_BUFFER){dr.want=0;return false;}
    if(!hold){
        unsigned start=dr_wires[from].start,end=dr_wires[from].end;
        if(!start||f<(float)start||(end&&f>=(float)end+1.f))return false;
        if(dr.want==3)return dr_swap(a);
        if(dr.wait_wire<=DR_CHORD)return false;     /* the other button may still come */
    }
    unsigned to=dr_wire_state(a,from,dr.want);
    if(!to||!wb_ready()){
        if(to)forge_log(1,"[wire] no bug ready");
        dr.want=0;
        return false;
    }
    dr.want=0;dr.cmd=dr.wait=0;
    dr_go(a,to,0,to==DS_ST_B?0:10,to==DS_AD||to==DS_HE);
    if(dr.state==to)dr_wire_begin(a,from,to);
    return true;
}
/* power sheathe: sword on the back, then the buff (frames of 147-150) */
static void dr_sheathe(Word a,float f){
    static const uint8_t back[4]={98 /* 100, but it can be left from 98 */,93,92,86},buff[4]={94,89,89,81};
    unsigned i=dr.state-DS_SH_F;
    int turn=f>=10.f?dr.veer:(int)((float)dr.veer*f*.1f);
    if(turn!=dr.veered){
        H(a,DR_WANT)=H(a,DR_YAW)=(uint16_t)(H(a,DR_YAW)+turn-dr.veered);
        dr.turn_yaw=(uint16_t)(dr.turn_yaw+turn-dr.veered);
        dr.veered=turn;
    }
    if(f>=(float)buff[i]&&!dr.kept){
        dr.kept=true;wb.buff=(float)WB_BUFF;
        forge_log(1,"[wire] sheathe buff on");
    }
    if(f>=(float)back[i]&&(B(a,BR_DRAWN)&1)){
        call(DR_DRAW,a,0,0,0);
        forge_log(1,"[wire] sheathed drawn=%u",B(a,BR_DRAWN)&1);
    }
}

static void dr_update(Word a){
    Word held=pad_held(),edge=held&~dr.prev;
    dr.prev=held;
    if((edge&0xffff)&&dr_keys<400){
        dr_keys++;
        forge_log(1,"[gs] key edge=%x held=%x state=%u f=%u",edge,held,dr.state,(unsigned)F(a,BR_CLOCK));
    }
    if(dr.leave){
        call(DR_REQUEST,a,1,0,0);
        if(H(a,BR_GROUP)!=16)dr_drop(a,"retry");
        return;
    }
    if(H(a,BR_MOTION)!=0x500+dr_phys){dr_exit(a,0,"motion");return;}
    if(!rise_owns_greatsword()){dr_exit(a,0,"style");return;}
    const DrState *s=&dr_states[dr.state];
    unsigned frames=mot_frames(s->mot);
    float f=F(a,BR_CLOCK);
    dr.ticks++;
    dr_root_turn(a,f);
    dr_rush(a,f);
    dr_hits(a,f);
    fe_tick(a,f,dr.level);
    if(!(dr.ticks%30)&&dr_beats<400){
        dr_beats++;
        forge_log(1,"[gs] beat state=%u f=%u ticks=%u charge=%u held=%x stick=%u yaw=%u pos=%d,%d",
            dr.state,(unsigned)f,dr.ticks,(unsigned)dr.charge,held,H(a,DR_STICK),H(a,DR_YAW),
            (int)F(a,BR_POS_X),(int)F(a,BR_POS_Z));
    }
    if(dw_is(dr.state)){dw_update(a,held,edge,f);return;}
    if(dr_charging(dr.state)){
        bool air=af_charging(dr.state);
        /* KyoTameTimeRateStyleChange 1.5 (user data): read as the strong charge that
         * ends the surge combo. WireEscape...TameRate 0.05: the charge all but stands
         * still in a leap out of it. 3915 and 4009 have no AddTameTime. */
        float rate=air?af_quick:dr.swift?1.5f:dr_leap_hold(dr.state)?.05f:
            dr.state==DS_BK_C3||dr.state==DS_BK_RG?0.f:1.f;
        if(f<(float)dr_tame[dr.state])rate=0.f;
        float quick=wb_focus()*rate;
        dr.charge+=quick;
        if((held&PAD_X)&&!af_is(dr.state))dr_charge_turn(a);
        /* in the air level 3 stays: the hunter cannot let go before the ground is there;
         * the same for a level brought along, until the link is over (GU drops it at 128) */
        if(dr.glow&&!dr.full&&rate>0.f&&!((air||dr.held)&&(B(a,DR_CH_LEVEL)&7)>=3)){
            float before=F(a,DR_CH_TIME),step=dw_step(a);
            call(DR_CH_TICK,a,0,0,0);
            /* our Focus or the one on the equipment, whichever is stronger */
            float gain=F(a,DR_CH_TIME)-before;
            if(rate!=1.f&&gain>0.f){gain*=rate;F(a,DR_CH_TIME)=before+gain;}
            if(quick>rate&&gain>0.f&&gain<step*quick)F(a,DR_CH_TIME)=before+step*quick;
        }
    }
    if(dr.parried){
        dr.parried=false;
        dr_go(a,DS_ST_OK,0,4,false);
        dr.boost=true;
        dr_unhurt(a,20.f);          /* rest of the same attack; own value */
        return;
    }
    if(af_update(a,held,edge,f))return;
    if(dr_sheathing(dr.state))dr_sheathe(a,f);
    if(dr_wire(a,held,&edge,f))return;
    unsigned cmd=dr_command(edge,held);
    /* the charge button may stay down through these (CmdType 15) */
    if(!cmd&&!dr.cmd&&(held&PAD_X)&&!(held&PAD_ZL)&&
       ((dr.state==DS_ST_OK&&dr.kept_charge&&f>=40.f)||(dr.state==DS_BK&&dr.back&&f>=95.f)))cmd=DC_X;
    if(cmd){dr.cmd=cmd;dr.age=0;}
    /* X let go a moment before A: still the tackle out of the charge */
    if(cmd==DC_A&&dr.ticks<=DR_SLIP&&(dr.state==DS_R1||dr.state==DS_R2||dr.state==DS_R3||dr.state==DS_RG||dr.state==DS_R2A)){
        dr.cmd=0;
        dr_go(a,dr.state==DS_R1?DS_TACKLE1:DS_TACKLE2,0,10,true);
        return;
    }
    else if(dr.cmd){
        Word key=dr.cmd==DC_A?PAD_A:dr.cmd==DC_X?PAD_X:dr.cmd==DC_XA?(PAD_X|PAD_A):0;
        dr.age++;
        /* a tackle asked for early in a charge waits for the charge to open it */
        if(dr.age>DR_BUFFER&&!(dr.cmd==DC_A&&dr_charging(dr.state))&&(!key||(held&key)!=key))dr.cmd=0;
    }
    if(dr.cmd){
        /* the stick decides between X and stick+X when the move starts */
        unsigned want=dr.cmd==DC_X&&H(a,DR_STICK)>=50?DC_FX:dr.cmd;
        const DrEdge *hit=0;
        for(unsigned i=0;i<DR_EDGES;i++){
            const DrEdge *e=&s->e[i];
            if(!e->cmd||f<(float)af_open(e)||(e->end&&f>=(float)e->end+1.f))continue;
            if(e->cmd==want){hit=e;break;}
            /* no stick variant on this move: plain X */
            if(want==DC_FX&&e->cmd==DC_X)hit=e;
            /* down from the air with X still held: these have no X+A, A counts */
            if(want==DC_XA&&e->cmd==DC_A&&(dr.state==DS_AL||dr.state==DS_TL||dr.state==DS_FL))hit=e;
        }
        if(hit){
            dr.cmd=0;
            if(hit->to==DS_EV_F){dr_evade(a);return;}
            dr_go(a,hit->to,0,hit->blend,true);
            return;
        }
    }
    if(dr_walk[dr.state]&&f>=(float)dr_walk[dr.state]&&H(a,DR_STICK)>=50&&!dr.cmd){
        dr_exit(a,0,"walk");
        return;
    }
    if(dr.state==DS_DRAW){
        if(f>=(float)DR_DRAWN||dr.ticks>=DR_DRAWN)dr_go(a,dr.after,0,10,true);
        return;
    }
    if(dr.state==DS_C1D&&!dr.kept&&f>=12.f){    /* 301 starts in the pose of frame 12 */
        dr.kept=true;
        if(!(held&PAD_X)){dr_go(a,DS_C1T,0,10,true);return;}
    }
    if(dr.state==DS_RG_L&&(B(a,DR_CH_LEVEL)&7)>=3&&(held&PAD_X)){
        dr_go(a,DS_RG_L2,0,10,false);       /* full charge pose, 4037 -> 4038 */
        return;
    }
    if(s->kind==DK_HOLD){
        if(!(held&PAD_X)||dr.charge>=(float)DR_CHARGE_MAX)
            dr_go(a,s->next,s->entry,s->blend,true);
        return;
    }
    if(s->kind==DK_HOLD1&&!dr.kept&&f>=(float)DR_HOLD_AT){
        dr.kept=true;               /* decided once, on this frame */
        if((held&PAD_X)&&f<(float)DR_HOLD_AT+3.f){dr_go(a,s->next,s->entry,s->blend,false);return;}
    }
    if(dr.state==DS_ST_L){
        if(dr.ticks>=51)dr_go(a,DS_ST_END,0,10,false);
        return;
    }
    /* clip end; the tick count covers a clock that stops short of it */
    if(f+1.f<(float)frames&&dr.ticks<frames-dr.start+DR_STALL)return;
    if(s->kind==DK_HOLD1){dr_go(a,DS_R1,12,4,true);return;}
    if(dr.state==DS_HE){af_go(a,DS_HE_J,0,0,-1);return;}
    if(dr.state==DS_AD&&(held&PAD_X)){dr_go(a,DS_AD_C,0,10,false);return;}    /* 4015 */
    dr_go(a,s->next,s->entry,s->blend,false);
}

/* Which standard Rise move a native ground attack request stands for. The known
 * requests are fixed; any other one that started outside group 16 without a
 * modifier goes by the buttons. */
static unsigned dr_entry_std(Word n){
    unsigned to=dr_entry(n);
    if(n==41)return DS_C1;
    if(to||n>=49||(ga_from!=1&&ga_from!=2))return to;
    Word held=pad_held();
    if(held&(PAD_L|PAD_R|PAD_ZL|PAD_ZR|PAD_Y|PAD_B))return DS_IDLE;
    held&=PAD_X|PAD_A;
    return held==(PAD_X|PAD_A)?DS_TO_RISE:held==PAD_A?DS_TO_WIDE:held==PAD_X?DS_C1:DS_IDLE;
}
static unsigned dr_entry_for(Word n){
    unsigned to=dr_entry_std(n);
    /* 3993, 4133: X with the sword sheathed or out of a roll */
    /* out of a roll X alone is the tackle, X with the stick the slash (237: 294, 4134) */
    if((skills&SK_SURGE)&&to==DS_C1&&n==41)return H(local_actor(),DR_STICK)<50?dr_map(DS_IDLE,DS_TO_TACKLE):DS_V1R;
    if((skills&SK_SURGE)&&to==DS_C1&&n==20)return DS_V1D;
    if(to==DS_C1&&n==20)return DS_C1D;                              /* 118-120: on the move */
    return to?dr_map(DS_IDLE,to):to;
}

/* Moves that GU starts with another action (16:0 A, 16:1 X+A, 16:41 X after a
 * roll, ...) are asked for as 16:19, so every one gets the native charge setup.
 * After 16:41 the hunter had no charge light although the same calls were made
 * (R4.4 test). The hammer likewise asks for its charge action before a charge.
 * The two draw attacks (20, 26) run the same native routine already. */
static Word dr_reroute(Word a,Word n,Word p){
    Word g=H(a,BR_GROUP);
    if(dr_force)return n;           /* the plugin's own request */
    if((g!=1&&g!=2)||n==DR_ENTRY||n==20||n==26||!(B(a,BR_DRAWN)&1)||B(a,DR_AIR)||
       !rise_owns_greatsword()||forge_graphics_isMenuOpen())return n;
    unsigned to=dr_entry_for(n);
    if(!to)return n;
    Word held=pad_held();
    if((held&PAD_ZL)&&(held&(PAD_X|PAD_A))&&wb_ready())to=dr_wire_state(a,DS_IDLE,held&PAD_A?2:1);
    if((held&PAD_ZL)&&(held&(PAD_X|PAD_A))==(PAD_X|PAD_A))to=DS_SWAP;
    dr_force=to;
    forge_log(1,"[gs] entry 16:%u p=%x -> 16:%u state=%u",n,p,DR_ENTRY,to);
    return DR_ENTRY;
}
static void dr_rerouted(Word a){
    if(dr_force&&(H(a,BR_GROUP)!=16||H(a,BR_ACTION)!=DR_ENTRY||B(a,DR_PHASE)))dr_force=0;
}

/* Called from the bind hook while GU's phase-0 tick runs: show the Rise clip
 * in place of GU's, so that no native frame is seen. */
static Word dr_enter_bind(Word a){
    unsigned to=dr_enter;
    dr_enter=0;
    Word held=pad_held();
    /* a sheathed sword is in the hand at once, so the arms must follow fast
     * (GU: blend 2) */
    unsigned blend=ga_from==16?10:H(a,BR_ACTION)==20?4:10;
    dr.state=DS_IDLE;dr.charge=0;dr.glow=false;dr.level=0;
    dr.owner=a;dr.action=H(a,BR_ACTION);dr.prev=held;dr.leave=0;
    dr.cmd=dr.wait=0;dr.age=dr.chord=0;dr.guarded=false;dr.rage=0;dr.turned=0;
    grip_from_back=dr.action==20;
    bool silk=dr_silk(to);
    if(!silk&&!dw_is(to)&&to!=DS_SWAP&&H(a,BR_MOTION)==0x502&&F(a,BR_CLOCK)<(float)DR_DRAWN){
        /* X or A held while GU draws the sword: it goes over to the attack at frame
         * 16, with the sword still coming off the back. Rise waits (2 -> 4120 at 35). */
        dr.after=to;dr.state=DS_DRAW;dr.ticks=0;dr.start=(unsigned)F(a,BR_CLOCK);dr.kept=false;
        dr.zl=dr.want=0;dr.back=dr.count=0;dr.boost=dr.parried=dr.full=dr.kept_charge=false;
        dr_mot=0;dr_phys=2;fl_mot=0;fe_end();
        forge_log(1,"[gs] draw goes on from f=%u, then state %u",dr.start,to);
        return dr.entered=true;
    }
    dr.zl=dr.want=0;dr.back=dr.count=0;dr.boost=dr.parried=dr.full=dr.kept_charge=false;
    dr.held=dr.swift=false;dr.count=dr_step(to);
    dr.entered=dr_bind(a,to,0,blend);
    if(!dr.entered)dr_mot=0;
    else if(silk)dr_wire_begin(a,DS_IDLE,to);
    return dr.entered;
}

#include "armor.inc"

static Word dr_tick(Word a,Word b,Word c,Word d){
    Word fresh=dr_fresh;
    if(a&&base&&a==local_actor()&&U(a,0)==base+BR_VT){
        dr_fresh=0;
        if(dr_on){
            if(a==dr.owner&&H(a,BR_GROUP)==16&&H(a,BR_ACTION)==dr.action&&dr_level(a)&&B(a,DR_PHASE)){
                dr_update(a);
                ar_tick(a);
                return 0;
            }
            dr_drop(a,"native");
        }
        Word n=H(a,BR_ACTION);
        unsigned late=dr_late;
        dr_late=0;
        if(fresh==n+1u&&(dr.entered||late)&&B(a,DR_PHASE)&&H(a,BR_GROUP)==16&&dr_level(a)){
            /* GU bound nothing in its phase 0, or the clip is missing */
            if(!dr.entered){
                dr_enter=late;dr_enter_bind(a);
                if(dr.entered)dw_began(a,late);
            }
            dr_on=true;
            if(!dr.entered){dr_exit(a,0,"entry");af_end(a,false,true);return 0;}
            dr.entered=false;
            if(dr_charging(dr.state))dr_glow(a,true);
            dr_update(a);
            ar_tick(a);
            return 0;
        }
        dr.entered=false;
        if(!B(a,DR_PHASE)&&H(a,BR_GROUP)==16&&dr_level(a)&&fl_orig&&
           rise_owns_greatsword()&&!forge_graphics_isMenuOpen()){
            unsigned to=dr_force?dr_force:dr_entry_for(n);
            dr_force=0;
            if(to){
                dr_enter=to;
                uint16_t yaw=H(a,DR_YAW);
                bool aloft=af_flying(a);
                float v[4];
                for(unsigned i=0;i<4;i++)v[i]=F(a,i<3?AF_VELOCITY+4*i:AF_GRAVITY);
                Word res=dr_orig?dr_orig(a,b,c,d):0;
                dr_enter=0;
                if(aloft&&H(a,BR_GROUP)==16){       /* GU's attack start is meant for the ground */
                    B(a,DR_AIR)=2;B(a,AF_JUMP)=1;
                    for(unsigned i=0;i<4;i++)F(a,i<3?AF_VELOCITY+4*i:AF_GRAVITY)=v[i];
                    af_state(a,to);
                }
                /* these go by the way the hunter faces, GU's aiming would turn first */
                if((to>DS_AD&&to<=DS_ST_B)||to==DS_SWAP)H(a,DR_WANT)=H(a,DR_YAW)=yaw;
                if(dr.entered&&H(a,BR_GROUP)==16)dw_began(a,to);
                if(H(a,BR_GROUP)==16&&H(a,BR_ACTION)==n&&B(a,DR_PHASE)){
                    dr_fresh=n+1u;
                    dr_late=dr.entered?0:to;
                }else if(dr.entered||H(a,BR_GROUP)==16)
                    forge_log(2,"[gs] entry not taken n=%u g=%u act=%u phase=%u drawn=%u bound=%u",n,
                        H(a,BR_GROUP),H(a,BR_ACTION),B(a,DR_PHASE),B(a,BR_DRAWN)&1,dr.entered);
                return res;
            }
        }
    }
    return dr_orig?dr_orig(a,b,c,d):0;
}

/* A pressed during a roll. Surge combo: its first sweep, as in Rise (235-237 ->
 * 4119). Charged combo: tackle out of the roll, asked for by the player.
 * Rise has it on X after a sideways roll (nodes 235/236 -> 291/292 -> 3921);
 * its lead-in clip 318 is used. GU's drawn roll always goes forward, so the
 * button is ours. X and X+A stay with GU's own
 * follow-up, which dr_entry_for() turns into the charge / rising slash. */
static bool dr_roll(Word a){
    if(H(a,BR_GROUP)!=1||H(a,BR_ACTION)!=6||!B(a,DR_PHASE)||!(B(a,BR_DRAWN)&1)||B(a,DR_AIR)||
       !rise_owns_greatsword()||forge_graphics_isMenuOpen()){dr_roll_a=dr_roll_wait=0;return false;}
    Word held=pad_held();
    if(held&(PAD_X|PAD_L|PAD_R|PAD_ZL|PAD_ZR)){dr_roll_a=0;return false;}
    if(pad_pressed()&PAD_A){if(!dr_roll_a)dr_roll_wait=0;dr_roll_a=1;}
    if(!dr_roll_a||++dr_roll_wait<=DR_CHORD||F(a,BR_CLOCK)<(float)DR_ROLL_FROM)return false;
    dr_roll_a=0;
    dr_force=dr_map(DS_IDLE,skills&SK_SURGE?DS_TO_WIDE:DS_TO_TACKLE);
    call(DR_REQUEST,a,16,DR_ENTRY,0);
    if(H(a,BR_GROUP)!=16){dr_force=0;return false;}
    forge_log(1,"[gs] %s from roll",skills&SK_SURGE?"sweep":"tackle");
    return true;
}

/* Silkbind out of standing, walking or a finished roll (GU still in charge). */
static bool dr_wire_idle(Word a){
    static unsigned want,age;
    Word g=a?H(a,BR_GROUP):0,n=a?H(a,BR_ACTION):0,held=pad_held();
    if(!a||U(a,0)!=base+BR_VT||dr_on||!fl_orig||(!(held&PAD_ZL)&&!want)||(held&PAD_L)||!(B(a,BR_DRAWN)&1)||
       B(a,DR_AIR)||!(g==2||(g==1&&(n==0||n==6)))||!rise_owns_greatsword()||forge_graphics_isMenuOpen()){want=0;return false;}
    Word edge=pad_pressed();
    if(!(held&PAD_ZL))edge=0;                       /* a short tap: ZL is up again */
    if(edge&PAD_A){want=2;age=0;}else if(edge&PAD_X){want=1;age=0;}
    if(!want)return false;
    if(age<=DR_CHORD&&(held&(PAD_X|PAD_A))==(PAD_X|PAD_A))want=3;
    if(++age>DR_BUFFER){want=0;return false;}
    if(!B(a,DR_PHASE)||(g==1&&n==6&&F(a,BR_CLOCK)<(float)DR_ROLL_FROM))return false;
    if(want!=3&&age<=DR_CHORD)return true;           /* X+A? GU waits as well */
    unsigned to=want==3?DS_SWAP:dr_wire_state(a,DS_IDLE,want);
    want=0;
    if(!to)return false;
    if(to!=DS_SWAP&&!wb_ready()){forge_log(1,"[wire] no bug ready");return false;}
    dr_force=to;
    call(DR_REQUEST,a,16,DR_ENTRY,0);
    if(H(a,BR_GROUP)!=16){dr_force=0;return false;}
    return true;
}
/* the walk's own tick, vt+0x31c (the hammer hooks the same slot, hammer.c:954) */
static Call dr_walk_next;
static Word dr_walk_tick(Word a,Word b,Word c,Word d){
    if(a&&base&&a==local_actor()&&(dr_wire_idle(a)||dw_idle(a)))return 0;
    return dr_walk_next?dr_walk_next(a,b,c,d):0;
}

#include "silk_tick.inc"

/* GU can take the hunter out of group 16 (hit, fall, quest end) without
 * another group-16 tick; forget the move as soon as that is visible. */
static void dr_poll(void){
    slot_watch();
    dr_enter=0;
    sw_poll(local_actor());
    fe_preload(local_actor());
    wb_step(local_actor());
    si_step(local_actor());
    Word a=local_actor();
    dw_recover(a);
    dw_resume(a);
    if(fly.on&&(a!=fly.actor||(!dr_on&&H(a,BR_GROUP)!=16)))af_end(a,false,false);
    if(!dr_on)return;
    if(!a||a!=dr.owner||U(a,0)!=base+BR_VT)dr_drop(0,"actor");
    else if(H(a,BR_GROUP)!=16||H(a,BR_ACTION)!=dr.action)dr_drop(a,"native");
}

static void dr_install(void){
    if(dr_tried||!base||!fl_orig)return;
    dr_tried=1;
    Word slot=base+BR_VT+DR_TICK_SLOT;
    if(!slot_take(&dr_patch,slot,DR_TICK_ORIG,(void*)dr_tick,&dr_orig,"attacks"))return;
    af_install();
    Word walk=base+BR_VT+DR_WALK_SLOT;
    static Patch walk_patch;
    slot_take(&walk_patch,walk,DR_WALK_ORIG,(void*)dr_walk_tick,&dr_walk_next,"walking");
    if(U(walk,0)!=(Word)(uintptr_t)dr_walk_tick)forge_log(2,"[wire] walk slot %x, silkbinds only from standing",U(walk,0));
    forge_log(1,"[gs] R12.7 driver ready states=%u skills=%u",(unsigned)DS_COUNT-1,skills);
}
