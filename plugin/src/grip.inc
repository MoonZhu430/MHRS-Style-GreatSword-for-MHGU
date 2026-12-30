/* Grip: hold GU's great sword where Rise holds it.
 *
 * Which hand (8 = left, 12 = right) or the back (2) carries the sword comes per
 * frame from Rise's WeaponHold property, the angle in the hand from its L/R_Weapon
 * tracks (`grip_full.inc`, keyed by Rise motion id).
 *
 * R10.4: the place in the hand is GU's own (mount table of the great sword, built
 * at 0x30af68: rows 0 right hand, 1 left hand, 2 back). With these three the
 * sword is within 2-5 cm of Rise's own weapon motions (tools/r10/palm.py).
 *
 * The weapon also has a motion of its own that slides the blade 100 units along
 * itself while it is on the back. GU picks it by the hunter's motion number
 * (0x308b3c) and takes "drawn" for numbers the weapon does not have, so for our
 * clips the hook below names the right one. The clips in which Rise slides the
 * blade (its _j002, 1.35 m) are in grip_slide().
 *
 * Hooks as in the references: placement base+0x3078b8 (hammer grip.inc), weapon
 * motion base+0x308b3c (shared-items/morph.inc, gu_adapter.c:2993). */
#include "grip_full.inc"
#include "grip_draw.inc"
#include "dash_table.inc"
/* motions below 700 are the Great Sword's own, above the wire and field banks */
static unsigned mot_slot(unsigned m) {
    return m < GRIP_MAX_MOT ? grip_mot_slot[m] : m <= DW_BASE + DW_LAST ? dw_slot[m - DW_BASE] : 0;
}
static unsigned mot_frames(unsigned m) {
    return m < GRIP_MAX_MOT ? grip_mot_frames[m] : m <= DW_BASE + DW_LAST ? dw_frames[m - DW_BASE] : 0;
}

static Call grip_orig_motion;
static bool grip_from_back;     /* the move on screen began with the sword sheathed */
static Call grip_orig_place;
static struct {
    Word actor, model;
    Word local[8], prev, joint, kind, cache;
} grip_mount;
static struct {
    Word actor, model;
    Word local[8], kind;
    bool valid;
} grip_back;
static Word grip_logged_mot = ~0u;
static Word grip_log_count;
static Word grip_miss_logs;

static void grip_attach(Word model, Word a, Word joint) {
    ((Call)(uintptr_t)U(U(model, 0), 0x48))(model, a, joint, 0);
}

static unsigned grip_slot_mot(unsigned phys) {
    for (unsigned m = 1; m < GRIP_MAX_MOT; m++)
        if (grip_mot_slot[m] == phys && grip_mot_frames[m]) return m;
    return 0;
}

/* Finds the Rise motion currently displayed for actor `a` (0 = not ours). */
static unsigned grip_current_mot(Word a) {
    /* R4.2: the bound id is already the Rise slot (field.inc skins the native
     * requests), so look the motion up straight from the actor. */
    Word mv = H(a, BR_MOTION);
    /* clips above slot 255 play through an alias slot, so ask the driver */
    if (dr_on && a == local_actor() && mv == 0x500 + dr_phys) return dr_mot;
    if (fl_mot && mv == fl_id && a == local_actor()) return fl_mot;
    if (mv >= 0x500 && mv < 0x500 + 512)
        return grip_slot_mot(mv - 0x500);
    return 0;
}

/* Returns true and fills the joint + local pose for the motion on screen. */
static bool grip_lookup(Word a, unsigned *mot_out, unsigned *joint_out,
                        float pos[3], float q[4]) {
    unsigned mot = grip_current_mot(a);
    if (mot >= DW_BASE) {               /* the sword is on the back in all of these */
        *mot_out = mot; *joint_out = 2;
        pos[0] = pos[1] = pos[2] = q[0] = q[1] = q[2] = 0.f; q[3] = 1.f;
        return true;
    }
    if (!mot) return false;
    float clk = F(a, BR_CLOCK);
    if (!(clk > 0.f)) clk = 0.f;
    unsigned f = (unsigned)clk;
    if (mot == 366 && grip_from_back && f < 34) {
        *mot_out = mot; *joint_out = f < 12 ? 2 : 12;
        for (unsigned i = 0; i < 4; i++) q[i] = f < 12 ? 0.f : grip_draw366[f - 12][i] * (1.f / 32767.f);
        pos[0] = -11.f; pos[1] = -2.f; pos[2] = 10.f;
        return true;
    }
    unsigned n = grip_mot_frames[mot];
    if (!n) return false;
    if (f >= n) f = n - 1;
    uint16_t pid = grip_ids[grip_mot_off[mot] + f];
    if (pid >= sizeof grip_poses / sizeof grip_poses[0]) return false;
    const GripPose *p = &grip_poses[pid];
    *mot_out = mot; *joint_out = p->joint;
    bool left = p->joint == 8;
    pos[0] = left ? 10.f : -11.f; pos[1] = left ? 0.f : -2.f; pos[2] = left ? 58.f : 10.f;
    q[0] = p->qx * (1.f / 32767.f); q[1] = p->qy * (1.f / 32767.f);
    q[2] = p->qz * (1.f / 32767.f); q[3] = p->qw * (1.f / 32767.f);
    return true;
}

/* How far the blade is slid along itself, 0 in the hand to 100 on the back. */
static float grip_slide(unsigned mot, unsigned joint, float f) {
    float from, to;                     /* frames of the slide */
    bool out = false;                   /* being drawn */
    switch (mot) {
    case 126: from = 0.f; to = 6.f; out = true; break;
    case 366: if (!grip_from_back) return 0.f; from = 0.f; to = 11.f; out = true; break;
    case 147: case 148: case 149: from = 90.f; to = 93.f; break;
    case 150: from = 80.f; to = 83.f; break;
    default: return joint == 2 ? 100.f : 0.f;
    }
    float t = f <= from ? 0.f : f >= to ? 1.f : (f - from) / (to - from);
    return 100.f * (out ? 1.f - t : t);
}
/* move a local pose along the blade */
static void grip_shift(Word model, float by) {
    float x = F(model, 0x50), y = F(model, 0x54), z = F(model, 0x58), w = F(model, 0x5c);
    F(model, 0x40) += by * 2.f * (x * z + w * y);
    F(model, 0x44) += by * 2.f * (y * z - w * x);
    F(model, 0x48) += by * (1.f - 2.f * (x * x + y * y));
}
static bool grip_ours(Word model, Word a) {
    return a && model && a == local_actor() && model == U(a, 0x23a0) && U(model, 0x30) == a &&
           rise_owns_greatsword() && !forge_graphics_isMenuOpen();
}
static Word grip_motion(Word model, Word a, Word c, Word d) {
    unsigned mot, joint;
    float pos[3], q[4];
    if (!grip_ours(model, a) || !grip_lookup(a, &mot, &joint, pos, q)) return grip_orig_motion(model, a, c, d);
    Word motion = H(a, BR_MOTION), clock = U(a, BR_CLOCK);
    H(a, BR_MOTION) = joint == 2 ? 0x500 : 0x501;       /* the weapon's own 0 sheathed, 1 drawn */
    F(a, BR_CLOCK) = 0.f;
    Word res = grip_orig_motion(model, a, c, d);
    H(a, BR_MOTION) = (uint16_t)motion;
    U(a, BR_CLOCK) = clock;
    return res;
}

static void grip_restore(void) {
    if (!grip_mount.actor) return;
    Word model = grip_mount.model;
    for (unsigned i = 0; i < 8; i++) U(model, 0x40 + i * 4) = grip_mount.local[i];
    U(model, 0x13c8) = grip_mount.prev;
    U(model, 0x13cc) = grip_mount.joint;
    U(model, 0x13d4) = grip_mount.kind;
    U(model, 0x1408) = grip_mount.cache;
    grip_mount.actor = 0;
}

static Word grip_place(Word model, Word a, Word c, Word d) {
    if (!grip_orig_place) return 0;
    bool owned = a && model && model == U(a, 0x23a0) && U(model, 0x30) == a;
    bool mine = owned && rise_owns_greatsword() && grip_current_mot(a) != 0 &&
                !forge_graphics_isMenuOpen();
    if (!owned && grip_miss_logs < 4 && a) {
        grip_miss_logs++;
        forge_log(1, "[grip] skip a=%x model=%x wm=%x ownerfield=%x", a, model, U(a, 0x23a0),
                  model ? U(model, 0x30) : 0);
    }
    /* GU works on from its own values, also when a clip of its own follows ours */
    if (owned || grip_mount.model == model) grip_restore();
    Word res = grip_orig_place(model, a, c, d);
    if (!owned) return res;
    /* Remember GU's own sheathed (back mount) pose for this equipment. */
    if (U(model, 0x13cc) == 2 && !(B(a, 0x2749) & 1)) {
        grip_back.actor = a;
        grip_back.model = model;
        grip_back.kind = U(model, 0x13d4);
        for (unsigned i = 0; i < 8; i++) grip_back.local[i] = U(model, 0x40 + i * 4);
        grip_back.valid = true;
    }
    if (!mine) return res;
    unsigned mot, joint;
    float pos[3], q[4];
    if (!grip_lookup(a, &mot, &joint, pos, q)) return res;
    grip_mount.actor = a;
    grip_mount.model = model;
    grip_mount.prev = U(model, 0x13c8);
    grip_mount.joint = U(model, 0x13cc);
    grip_mount.kind = U(model, 0x13d4);
    grip_mount.cache = U(model, 0x1408);
    for (unsigned i = 0; i < 8; i++) grip_mount.local[i] = U(model, 0x40 + i * 4);
    Word native_joint = grip_mount.joint;
    if (joint == 2) {
        if (grip_back.valid && grip_back.actor == a && grip_back.model == model) {
            for (unsigned i = 0; i < 8; i++) U(model, 0x40 + i * 4) = grip_back.local[i];
            U(model, 0x13d4) = grip_back.kind;
        }
        grip_shift(model, grip_slide(mot, 2, F(a, BR_CLOCK)) - 100.f);
        U(model, 0x13c8) = grip_mount.joint;
        U(model, 0x13cc) = 2;
        U(model, 0x1408) = 0;
        grip_attach(model, a, 2);
    } else {
        for (unsigned i = 0; i < 3; i++) F(model, 0x40 + 4 * i) = pos[i];
        for (unsigned i = 0; i < 4; i++) F(model, 0x50 + 4 * i) = q[i];
        grip_shift(model, grip_slide(mot, joint, F(a, BR_CLOCK)));
        U(model, 0x13c8) = grip_mount.joint;
        U(model, 0x13cc) = joint;
        U(model, 0x13d4) = 1;
        U(model, 0x1408) = 0;
        grip_attach(model, a, joint);
    }
    if (grip_log_count < 40 && (mot != grip_logged_mot || grip_log_count < 3)) {
        grip_logged_mot = mot;
        grip_log_count++;
        forge_log(1, "[grip] place mot=%u joint=%u nativejoint=%u back=%u pos=%.1f,%.1f,%.1f",
                  mot, joint, native_joint, grip_back.valid ? 1u : 0u, pos[0], pos[1], pos[2]);
    }
    return res;
}

static void grip_install(void) {
    if (grip_orig_place || !base) return;
    Word site = base + 0x3078b8;
    Word w0 = U(site, 0), w1 = U(site, 4);
    if (!((w0 == 0xe92d4bf0 && w1 == 0xe28db018) || (w0 == 0xe51ff004 && w1 && !(w1 & 3)))) {
        forge_log(2, "[grip] place site pattern mismatch %x %x", w0, w1);
        return;
    }
    forge_hook_create((void *)site, (void *)grip_place, (void **)&grip_orig_place);
    forge_log(grip_orig_place ? 1 : 2, "[grip] weapon place hook %s site=%x orig=%x",
              grip_orig_place ? "ready" : "failed", site, grip_orig_place ? base + 0x3078b8 : 0);
    Word motion = base + 0x308b3c;
    if (!((U(motion, 0) == 0xe92d47f0 && U(motion, 4) == 0xed2d8b02) || U(motion, 0) == 0xe51ff004)) {
        forge_log(2, "[grip] weapon motion site mismatch %x %x", U(motion, 0), U(motion, 4));
        return;
    }
    forge_hook_create((void *)motion, (void *)grip_motion, (void **)&grip_orig_motion);
    forge_log(grip_orig_motion ? 1 : 2, "[grip] weapon motion hook %s", grip_orig_motion ? "ready" : "failed");
}
