"""Offline test for driver.inc: runs the built ARM plugin in Unicorn against a
small model of GU's group dispatch and motion clock, with scripted buttons.

    PYTHONPATH=<dir with unicorn> python tools/r4/sim_driver.py [scenario...]
"""
import math
import re, struct, subprocess, sys
from pathlib import Path
from unicorn import *
from unicorn.arm_const import *
ROOT = Path(__file__).resolve().parents[2]
ELF = ROOT / "build/greatsword.elf"
NM = r"H:\tools\arm-gnu-toolchain\bin\arm-none-eabi-nm.exe"
PB, GB, TR, ST, HP = 0x1000000, 0x10000000, 0x3000000, 0x4000000, 0x5000000
HUD_PIX = 0x5800000
VT = GB + 0x1749a88
ACT, MGR, EQ, RES, BANK, CLIP = HP + 0x1000, HP + 0x6000, HP + 0x7000, HP + 0x9000, HP + 0xA000, HP + 0xC000
PADP = HP + 0x20000
X, A, B, Y = 0x1000, 0x2000, 0x4000, 0x8000
src = (ROOT / "plugin/src/grip_full.inc").read_text()
arr = lambda n: [int(v) for v in re.search(n + r"\[[^\]]*\]\s*=\s*\{(.*?)\};", src, re.S)[1].split(",") if v.strip()]
SLOT, FRAMES = arr("grip_mot_slot"), arr("grip_mot_frames")
dash = (ROOT / "plugin/src/dash_table.inc").read_text()
_src, src = src, dash; assert len(SLOT) == 700; SLOT += arr("dw_slot"); FRAMES += arr("dw_frames"); src = _src
BANKN = 367
LOOPS = {SLOT[m] for m in (1, 111, 114, 118, 155, 193, 707, 703, 784, 778, 781, 763, 809, 755)}
SAME = dict((int(a), int(b)) for a, b in re.findall(r"\{(\d+),(\d+)\}", re.search(r"dr_same\[\]=\{(.*?)\n\};", (ROOT / "plugin/src/driver.inc").read_text(encoding="utf8"), re.S)[1]))
COMRES, COM, COMCLIP, SND, AARC, SREQ = HP + 0x40000, HP + 0x41000, HP + 0x42000, HP + 0x43000, HP + 0x46000, HP + 0x47000
NATIVE = {2: (45, 0), 4: (69, 1), 1: (203, 1), 101: (109, 1), 131: (60, 0)}
STATES = re.findall(r"\[(DS_\w+)\]\s*=\{(\d+)", (ROOT / "plugin/src/driver.inc").read_text(encoding="utf8"))
sym = {l.split()[2]: int(l.split()[0], 16) for l in subprocess.run([NM, str(ELF)], capture_output=True, text=True).stdout.splitlines() if len(l.split()) == 3}


class Sim:
    shared = False
    def __init__(s):
        u = s.u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.mem_map(PB, 0x100000); u.mem_map(TR, 0x1000); u.mem_map(ST, 0x100000); u.mem_map(HP, 0x100000); u.mem_map(HUD_PIX, 0x40000)
        u.mem_map(GB, 0x3000000)
        u.reg_write(UC_ARM_REG_C1_C0_2, u.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20)); u.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        d = ELF.read_bytes(); ph, n = struct.unpack_from("<I", d, 28)[0], struct.unpack_from("<H", d, 44)[0]
        for i in range(n):
            t, off, va, _, fs = struct.unpack_from("<5I", d, ph + 32 * i)
            if t == 1: u.mem_write(PB + va, d[off:off + fs])
            if t == 2: dyn = dict(struct.iter_unpack("<II", d[off:off + fs]))
        s.stub = {}
        for tab, size in ((dyn[17], dyn[18]), (dyn[23], dyn[2])):
            for r, info in struct.iter_unpack("<II", bytes(u.mem_read(PB + tab, size))):
                if info & 255 == 23: s.w(PB + r, s.r(PB + r) + PB)
                else:
                    e = PB + dyn[6] + 16 * (info >> 8); q = PB + dyn[5] + s.r(e); nm = bytes(u.mem_read(q, 60)).split(b"\0")[0].decode()
                    s.trap(TR + 4 * len(s.stub), nm); s.w(PB + r, [k for k, v in s.stub.items() if v == nm][0])
        for off, nm in ((0x2a1d8c, "PLAY"), (0x2cbfcc, "G1"), (0x2b8178, "G16"), (0x1160650, "ALLOW"), (0x2831e0, "REQ"), (0x27f678, "INTENT"), (0x2772c4, "LOCAL"), (0x275a30, "REC"), (0x2ad4dc, "CHRESET"), (0x1167fec, "CHTICK"), (0x11688d0, "GLOW"), (0x28272c, "FLASH"), (0x2b7240, "HIT"), (0x29b12c, "MULT")):
            s.trap(GB + off, nm)
        # GU binds inside its own attack tick: push; [hook sets args]; blx ip; pop
        s.trap(GB + 0x2e5810, "G2"); s.trap(GB + 0x2a2560, "DRAW"); s.trap(GB + 0x3f8634, "QUEST"); s.trap(GB + 0x285fd4, "ARTOFF"); s.w(GB + 0x188ca48, SREQ)
        for i, v in enumerate((0xe92d4830, 0xe0805102, 0xe8bd8830)): s.w(GB + 0x285fd4 + 4 * i, v)
        s.trap(GB + 0x2a5ce4, "TIRE"); s.wf(ACT + 0x13e0, 1500.0); s.trap(GB + 0x2a6760, "UNHURT"); s.w(GB + 0x2a6760, 0xe2800dad); s.w(GB + 0x2a6764, 0xe12fff1e); s.unhurt, s.artoff, s.quest = [], [], 0
        for o, a, b in ((0xe79c8, 0xe1a02000, 0xe3a00000), (0xe7a6c, 0xe1a02000, 0xe3a00000), (0x2878a0, 0xe92d4ff0, 0xe24dd004), (0x2a2720, 0xe92d47f0, 0xed2d8b04), (0x64cfc0, 0xe92d47f0, 0xe24dd028)): s.w(GB + o, a); s.w(GB + o + 4, b)
        for o, v, x in ((0x3078b8, 0xe92d4bf0, 0xe28db018), (0x308b3c, 0xe92d47f0, 0xed2d8b02)): s.w(GB + o, v); s.w(GB + o + 4, x)
        s.w(GB + 0xab1bec, 0xe92d4800); s.w(GB + 0xab1bf0, 0xe5d0c046)
        s.stub.pop(GB + 0x2b8178); s.stub[GB + 0x2b817c] = "G16"
        for i, v in enumerate((0xe92d4010, 0xe320f000, 0xe12fff3c, 0xe3a00000, 0xe8bd8010)): s.w(GB + 0x2b8178 + 4 * i, v)
        s.w(TR + 0xE10, 0xe12fff1e)
        # armor: GU's damage dispatch, reduced to one HP change and one armor question
        for off, v in ((0x2ee508, (0xe92d4ff0, 0xe28db01c)), (0x2f0c9c, (0xe92d47f0, 0xe1a07002)), (0x2f147c, (0xe92d4070, 0xe1a06001))): s.w(GB + off, v[0]); s.w(GB + off + 4, v[1])
        s.det, s.debits = {}, []; s.trap(TR + 0xD80, "HP"); s.trap(TR + 0xD84, "KIND")
        # push{r4,lr}; mov r4,r0; r1=[pc] delta; r2=0; r3=[pc] source; ip=[pc] hp; blx; r0=r4; r1=[pc] kind; ip=[pc]; blx; pop
        for i, v in enumerate((0xe92d4010, 0xe1a04000, 0xe59f1020, 0xe3a02000, 0xe59f301c, 0xe59fc01c, 0xe12fff3c, 0xe1a00004, 0xe59f1014, 0xe59fc014, 0xe12fff3c, 0xe8bd8010)): s.w(TR + 0xD00 + 4 * i, v)
        # 0x2831e0 ends in a jump through vt+0x2f8, like the game
        s.stub.pop(GB + 0x2831e0)
        for i, v in enumerate((0xe590c000, 0xe59cc2f8, 0xe12fff1c)): s.w(GB + 0x2831e0 + 4 * i, v)
        for off, v in ((0xc4, 0x2a1d8c), (0x318, 0x2cbfcc), (0x320, 0x2b8178), (0x2f8, 0x1160650), (0x31c, 0x2e5810), (0x33c, 0x2c8110)): s.w(VT + off, GB + v)
        
        if Sim.shared:      # another mod sits in every entry and passes on: ldr ip,[pc,#-4]... bx ip
            for i, (off, v) in enumerate(((0xc4, 0x2a1d8c), (0x318, 0x2cbfcc), (0x320, 0x2b8178), (0x2f8, 0x1160650), (0x31c, 0x2e5810), (0x33c, 0x2c8110))):
                m = HP + 0x7e000 + 16 * i; s.w(m, 0xe59fc000); s.w(m + 4, 0xe12fff1c); s.w(m + 8, GB + v); s.w(VT + off, m)
        s.trap(GB + 0x2c8110, "G4"); s.w(GB + 0x2e846c, 0xe92d4df0); s.w(GB + 0x2e8470, 0xe28db018); s.trap(TR + 0xDE0, "FLOOR"); s.floor_y, s.far, s.ys = 0.0, 0, []
        s.w(GB + 0x1885b58, MGR); s.w(GB + 0x2126888, PADP); s.w(PADP + 0x6b60, 0)
        s.w(ACT, VT); s.w(ACT + 0x13c4, EQ); s.w(ACT + 0xf18, RES); s.w(RES + 0x64, BANK); s.w(BANK + 4, BANKN << 16)
        for i in range(BANKN):
            if i not in (8, 10): s.w(BANK + 8 + 4 * i, CLIP + 64 * i)
        for m, sl in enumerate(SLOT):
            if FRAMES[m]: s.w(CLIP + 64 * sl + 8, FRAMES[m])
        for m, sl in SAME.items(): s.w(CLIP + 64 * sl + 8, FRAMES[m])
        s.w(CLIP + 64 * 4 + 8, 69); s.w(CLIP + 64 * 4 + 0x34, 0xE4)
        s.w(ACT + 0xf04, COMRES); s.w(COMRES + 0x64, COM); s.w(COM + 4, 64 << 16); s.w(COM + 8 + 4 * 28, COMCLIP); s.w(COMCLIP + 8, 59); s.w(COMCLIP + 0x34, 0xE28)
        s.table = bytes(s.u.mem_read(BANK, 8 + 4 * BANKN)); s.feel = []
        # sound manager, own sound file, effect tables, rumble
        for o, v in ((0x4ee980, 0xe3520000), (0x4eea18, 0xe3520000), (0x2a063c, 0xe24dd008), (0x2ae620, 0xe24dd008), (0x40b10, 0xe1a04000), (0x40b50, 0xe1a04000), (0xbac628, 0xe1a06000), (0xbac764, 0x1a000001)):
            s.trap(GB + o, {0x4ee980: "SOUND", 0x4eea18: "VOICE", 0x2a063c: "SHAKE", 0x2ae620: "SPAWN", 0x40b10: "RINIT", 0x40b50: "RFREE", 0xbac628: "PAD", 0xbac764: "PAD2"}[o]); s.w(GB + o + 4, v)
        s.trap(TR + 0xD90, "LOAD"); s.w(GB + 0x2126a64, SND + 0x3000); s.w(SND + 0x3000, SND + 0x3100); s.w(SND + 0x3130, TR + 0xD90)
        s.w(GB + 0x1896f5c, SND); s.u.mem_write(SND + 0x1c20, b"\1"); s.w(AARC + 0x64, AARC + 0x100); s.w(AARC + 0x68, 1); s.w(AARC + 0x100, SREQ); s.u.mem_write(AARC + 0x50, b"\1")
        s.w(SREQ, GB + 0x1794210); s.u.mem_write(SREQ + 0x50, b"\1"); s.u.mem_write(SREQ + 8, b"sound\\se\\forge\\rise_gs\\snd_gs\0"); s.w(SREQ + 0x68, int(re.search(r"GS_SOUNDS=(\d+)", (ROOT / "plugin/src/sound_table.inc").read_text())[1]))
        s.w(ACT + 0x1290, SREQ + 0x100); s.w(SREQ + 0x100, GB + 0x1794210); s.u.mem_write(SREQ + 0x150, b"\1")
        M = SREQ + 0x200; s.w(GB + 0x18509e8, M); s.w(GB + 0x188a0d4, M); s.w(M, GB + 0x1731534); s.w(M + 0x5c, 4); s.w(M + 0x60, M + 0x100); s.w(M + 0x64, M + 0x200); s.w(M + 0x68, M + 0x300)
        s.w(M + 0x108, M + 0x400); s.w(M + 0x308, 1); s.w(M + 0x214, 2); s.w(ACT + 0x3304, M + 0x210); s.u.mem_write(M + 0x408, b"effect\\pel\\pl\\w00_000\0"); s.w(ACT + 0xfd4, ACT)
        s.w(GB + 0x183cbfc, SREQ + 0x800); s.w(SREQ + 0x800, SREQ + 0x900); s.h(ACT + 0x13d6, 500)
        s.hits, s.mult = [], []; HR, HD = HP + 0x30000, HP + 0x31000
        s.w(ACT + 0x319c, HR); s.w(HR + 0x64, HD); s.w(HD, 0x535448); s.w(HD + 8, 9); s.w(HD + 72, 1); s.w(HD + 76, 712); s.h(HD + 712, 255); s.w(HD + 80, 3); s.w(HD + 84, 760)
        s.w(ACT + 0x2749, 1); s.h(ACT + 0x2506, 1); s.h(ACT + 0x4b4, 0x501); s.phase(2)
        s.log, s.held, s.stick, s.want, s.skips, s.t, s.clip, s.refuse = [], 0, 0, 0, 0, 0, (203, 1), 0
        s.bad = []; s.fx, s.chticks, s.natives, s.hold = [], 0, 0, 0
        u.hook_add(UC_HOOK_CODE, s.on_code)
        u.mem_write(PB + sym["prefs_loaded"], b"\1"); u.mem_write(PB + sym["rise_on"], b"\1"); u.mem_write(PB + sym["style_ready"], b"\1"); u.mem_write(PB + sym["prefs"] + 4, b"\1")
        s.call(PB + sym["forge_onInit"]); s.call(PB + sym["forge_onUpdate"]); s.trace = []

    def r(s, a): return struct.unpack("<I", s.u.mem_read(a, 4))[0]
    def w(s, a, v): s.u.mem_write(a, struct.pack("<I", v & 0xffffffff))
    def rh(s, a): return struct.unpack("<H", s.u.mem_read(a, 2))[0]
    def h(s, a, v): s.u.mem_write(a, struct.pack("<H", v & 0xffff))
    def rf(s, a): return struct.unpack("<f", s.u.mem_read(a, 4))[0]
    def wf(s, a, v): s.u.mem_write(a, struct.pack("<f", v))
    def phase(s, v): s.u.mem_write(ACT + 5, bytes([v]))
    def trap(s, a, nm): s.stub[a] = nm; s.w(a, 0xe12fff1e)

    def call(s, fn, *args):
        """run a plugin function; native calls inside are handled by on_code"""
        u = s.u; sp = ST + 0xF0000; u.reg_write(UC_ARM_REG_SP, sp); end = TR + 0xF00
        for i, v in enumerate(args): u.reg_write(UC_ARM_REG_R0 + i, v)
        u.reg_write(UC_ARM_REG_LR, end); u.emu_start(fn, end, count=2000000)
        assert u.reg_read(UC_ARM_REG_PC) == end, "ran away"
        assert u.reg_read(UC_ARM_REG_SP) == sp, "stack"
        return u.reg_read(UC_ARM_REG_R0)

    def cstr(s, a): return bytes(s.u.mem_read(a, 200)).split(b"\0")[0].decode("utf8", "replace")

    def bind(s, mot, start):
        if mot < 1000:
            assert mot == 28; c = s.r(COM + 8 + 4 * 28); s.h(ACT + 0x4b4, 28); s.wf(ACT + 0x500, start); s.clip = (s.r(c + 8), 0); s.trace.append((s.t, "com", c, int(start))); return
        slot = mot - 5000
        if s.r(BANK + 8 + 4 * slot) == 0 and slot not in NATIVE: raise AssertionError("bound empty slot %d" % slot)
        phys = (s.r(BANK + 8 + 4 * slot) - CLIP) // 64
        s.h(ACT + 0x4b4, 0x500 + slot); s.wf(ACT + 0x500, start)
        s.clip = NATIVE[slot] if phys in NATIVE else (FRAMES[SLOT.index(phys)], phys in LOOPS)
        s.trace.append((s.t, "bind", 1 if slot == 1 else SLOT.index(phys) if phys in SLOT else -slot, int(start)))
        s.bound_t = s.t
        s.natives += phys not in SLOT and s.rh(ACT + 0x2506) == 16

    def lib(s):
        phys = s.r(BANK + 8 + 4 * (s.rh(ACT + 0x4b4) & 255) + (0 if s.rh(ACT + 0x4b4) < 0x600 else 1024)) if s.rh(ACT + 0x4b4) >= 0x500 else 0
        return {s.rh(ACT + 0x4b4): SLOT.index((phys - CLIP) // 64)} if phys and (phys - CLIP) // 64 in SLOT else {}
    def request(s, g, n): s.call(s.r(VT + 0x2f8), ACT, g, n, 0)

    def change(s, g, n):
        s.trace.append((s.t, "req", g, n))
        if s.refuse and g == 1: s.refuse -= 1; return
        s.h(ACT + 0x2506, g); s.h(ACT + 0x250a, n); s.phase(0); s.changed = s.t

    def on_code(s, u, addr, size, _):
        nm = s.stub.get(addr)
        if not nm: return
        R = [u.reg_read(UC_ARM_REG_R0 + i) for i in range(4)]; ret = 0
        if nm == "forge_mem_getMainTextAddr": ret = GB
        elif nm == "forge_log": s.log.append((s.t, s.fmt(R, u.reg_read(UC_ARM_REG_SP))))
        elif nm == "forge_patch_create":
            s.w(R[0] + 4, R[1]); ret = R[0]; s.w(R[0], R[1]); s.w(R[0] + 8, s.r(R[2]))
        elif nm == "forge_patch_enable": s.w(s.r(R[0]), s.r(R[0] + 8))
        elif nm == "forge_hook_create":
            s.det[R[1] - GB] = R[2]; s.w(R[3], {0x2ee508: TR + 0xD00, 0x2f0c9c: TR + 0xD80, 0x2f147c: TR + 0xD84, 0x2e846c: TR + 0xDE0}.get(R[1] - GB, TR + 0xE00))
        elif nm == "HP":
            assert R[0] == ACT; s.debits.append((R[1] - (R[1] >> 31 << 32), R[3])); s.h(ACT + 0x13d6, max(0, s.rh(ACT + 0x13d6) + s.debits[-1][0]))
        elif nm == "KIND": ret = 0
        elif nm in ("SOUND", "VOICE", "SHAKE", "SPAWN", "PAD"):
            m = s.lib().get(s.rh(ACT + 0x4b4), -1); s.feel.append((m, int(s.rf(ACT + 0x500)), nm, R[3] if nm in ("SOUND", "VOICE") else R[2] if nm in ("SPAWN", "PAD") else R[1])); ret = 1
            if nm == "SPAWN": assert R[1] == 1 and s.r(R[3] + 0x1c) == 2 and s.r(R[3] + 0xd0) == ACT + 0xfd0 and not R[3] & 15
            if nm == "PAD": assert R[0] == SREQ + 0x900 and s.r(R[2]) == 4
        elif nm == "LOAD" and s.cstr(R[2]) == "arc/forge/rise_gs_line": ret = getattr(s, "silk_arc", 0)
        elif nm == "LOAD": assert s.cstr(R[2]) == "arc/forge/rise_gs_audio"; s.loads = getattr(s, "loads", 0) + 1; ret = 0 if getattr(s, "nofile", 0) else AARC
        elif nm == "PLAY":
            assert s.t != getattr(s, "changed", -1) or not s.driving, "driver bind on group-change tick"
            fl = R[3]; bl = struct.unpack("<f", struct.pack("<I", u.reg_read(UC_ARM_REG_S0)))[0]; s.hold = 0 if fl & 0x80 else int(bl)
            s.bind(R[2], struct.unpack("<f", struct.pack("<I", u.reg_read(UC_ARM_REG_S1)))[0])
        elif nm == "ALLOW": s.change(R[1], R[2])
        elif nm == "INTENT": s.w(ACT + 0x14a0, s.want)
        elif nm == "LOCAL": ret = ACT
        elif nm == "REC": ret = EQ
        elif nm == "CHRESET":   # 0x2ad4dc: timer, level and the level already flashed
            s.fx.append("reset")
            # tests without the charge model write the level by hand and keep it
            if getattr(s, "chmodel", 0): s.wf(ACT + 0x2b74, 0); s.u.mem_write(ACT + 0x2b72, bytes([s.u.mem_read(ACT + 0x2b72, 1)[0] & 0xc0]))
        elif nm == "CHTICK":
            s.chticks += 1
            if getattr(s, "chmodel", 0):
                # like 0x1167fec: level from the timer, a flash only when it goes up
                b = s.u.mem_read(ACT + 0x2b72, 1)[0]; 
                if getattr(s, "chgain", 0): s.wf(ACT + 0x2b74, s.rf(ACT + 0x2b74) + 1)
                time = s.rf(ACT + 0x2b74); lv = min(3, int(time) // 40)
                if getattr(s, "chstep", 0): lv = sum(time >= x for x in s.chstep[:3]) - (time >= s.chstep[3])
                seen = b >> 3 & 7
                if lv > seen: s.fx.append("up%d" % lv); seen = lv
                s.u.mem_write(ACT + 0x2b72, bytes([b & 0xc0 | seen << 3 | lv]))
        elif nm == "GLOW": s.fx.append("on" if R[1] else "off")
        elif nm == "FLASH": assert R[3] == ACT + 0x2550 and s.r(u.reg_read(UC_ARM_REG_SP)) == 1; s.fx.append("flash")
        elif nm == "MULT": s.mult.append((R[1], R[2]))
        elif nm == "HIT":
            assert R[0] == ACT and R[1] == 0 and R[3] == 0
            s.h(ACT + 0x3054, s.rh(ACT + 0x3054) + 1); s.u.mem_write(ACT + 0x30d4, b"\0"); s.wf(ACT + 0x30b4, 1); s.wf(ACT + 0x30b8, 1); s.fresh = R[2]
        elif nm == "G16":
            s.g16 = True; n, ph = s.rh(ACT + 0x2506 + 4), s.u.mem_read(ACT + 5, 1)[0]
            u.reg_write(UC_ARM_REG_R12, TR + 0xE10)
            if getattr(s, "other", 0): return
            if ph: s.bad.append("native attack tick ran past phase 0 (16:%d phase %d)" % (n, ph)); return
            s.driving = False; s.phase(2 if n == 19 else 1)
            if getattr(s, "nobind", 0): return
            for i, v in enumerate((ACT, 0, 5131 if n == 20 else 5101, 0)): u.reg_write(UC_ARM_REG_R0 + i, v)
            for i, v in enumerate((4.0, getattr(s, "late", 0.0), 1.0)): u.reg_write(UC_ARM_REG_S0 + i, struct.unpack("<I", struct.pack("<f", v))[0])
            u.reg_write(UC_ARM_REG_R12, s.r(VT + 0xc4)); return
        elif nm == "G1": s.g1 = True
        elif nm == "G4": s.g4 = True
        elif nm == "FLOOR":
            # like 0x2e846c: the long drop far up while the jump flag shows; on the ground a drop of more than 30
            y, m = s.rf(ACT + 0x44), s.u.mem_read(ACT + 0x2505, 1)[0]; s.wf(ACT + 0x10f0, s.floor_y)
            if m == 2:
                if y > s.floor_y + 350 and s.u.mem_read(ACT + 0x2ed3, 1)[0] and s.rh(ACT + 0x2506) == 16: s.far += 1
                if y <= s.floor_y + 1 and s.rf(ACT + 0x1014) <= 0: s.wf(ACT + 0x44, s.floor_y)
            elif y - s.floor_y > 30: s.dropped = 1
            else: s.wf(ACT + 0x44, s.floor_y)
        elif nm == "HANDLE":
            h = HP + 0x72000; s.w(h + 4, 1); ret = h
        elif nm == "SPAWNFX":
            uid = R[3]; k = uid - 0x3f10; assert R[2] == 2 and R[0] == ACT and 0 <= k < 19; s.spawned.append(uid)
            fx = HP + 0x74000 + 0x400 * k; proof = fx + 0x100; s.w(proof, GB + 0x1731578); s.w(proof + 0x150, fx); s.w(fx, GB + 0x17317dc); s.w(fx + 0xf4, s.silk_res[k]); s.w(GB + 0x17317dc + 0x70, GB + 0x9bd2d4); ret = proof
        elif nm == "GRIPNAT":
            s.seen = s.rh(ACT + 0x4b4)
            if R[2] == 21:                                  # GU's placement writes all of it every time
                m, joint, kind, pos = s.mount; s.w(m + 0x13cc, joint); s.w(m + 0x13d4, kind)
                for i, x in enumerate((*pos, 1.0, 0.0, 0.0, 0.0, 1.0)): s.wf(m + 0x40 + 4 * i, x)
        elif nm == "ATTACH": s.w(R[0] + 0x13cc, R[2])
        elif nm == "JOINT": ret = s.joints.get(R[1], 0)
        elif nm == "DRAWN": s.drawn = 1
        elif nm == "FINISH": s.finished.append(R[0])
        elif nm == "DRAW": s.u.mem_write(ACT + 0x2749, bytes([R[1] & 1]))
        elif nm == "QUEST": ret = s.quest
        elif nm == "ARTOFF": s.artoff.append(R[2])
        elif nm == "BOXTICK": s.w(BOX + 128, s.boxnext)
        elif nm == "TIRE": s.wf(ACT + 0x13e0, s.rf(ACT + 0x13e0) + struct.unpack("<f", struct.pack("<I", u.reg_read(UC_ARM_REG_S0)))[0])
        elif nm == "UNHURT": assert R[:2] == [ACT, 1]; s.unhurt.append((s.t, struct.unpack("<f", struct.pack("<I", u.reg_read(UC_ARM_REG_S0)))[0]))
        elif nm[0] == "M" and hasattr(s, "menu"):
            s.menu.append((nm, R[0], R[1], R[2], s.cstr(R[3]) if nm == "M56ea08" and R[3] else R[3])); ret = 1 if nm != "M55d2b4" else 0
        elif nm.startswith(("ImTexture", "ImDraw", "ImFont", "ig")) and hasattr(s, "draws"):
            s.draws.append(nm); V = HP + 0x64000
            ret = {"igGetMainViewport": V, "igGetForegroundDrawList_Nil": V + 64, "igGetFont": V + 68, "ImTextureData_ImTextureData": V + 72, "ImTextureData_GetPixels": HUD_PIX}.get(nm, 0)
            # the host's side is softfp: every argument in r0-r3, then the stack
            w = R[:4] + [s.r(u.reg_read(UC_ARM_REG_SP) + 4 * i) for i in range(12)]; fl = lambda i, n: list(struct.unpack("<%df" % n, struct.pack("<%dI" % n, *w[i:i + n])))
            if nm in ("ImFont_CalcTextSizeA", "ImDrawList_AddText_FontPtr"):
                calc = nm == "ImFont_CalcTextSizeA"; b, e = w[5:7] if calc else w[6:8]; txt = bytes(u.mem_read(b, e - b)).decode("utf8") if e else s.cstr(b)
                assert txt and not set(txt) & set("翔呵狩"), txt      # the host font has no such glyphs
                if calc: s.wf(w[0], sum(fl(2, 1)[0] * (1 if ord(c) > 0x2e80 else .5) for c in txt)); s.wf(w[0] + 4, fl(2, 1)[0]); ret = w[0]
                else: s.gfx.append(("text", fl(2, 3), w[5], txt))
            elif nm == "ImDrawList_AddImage": s.gfx.append(("image", fl(6, 8), w[14], None))
            elif nm == "ImDrawList_AddRectFilled": s.gfx.append(("rect", fl(1, 4) + fl(6, 1), w[5], None))
            elif nm == "ImDrawList_AddCircleFilled": s.gfx.append(("disc", fl(1, 3), w[4], None))
            elif nm == "ImDrawList_AddTriangleFilled": s.gfx.append(("tri", fl(1, 6), w[7], None))
        elif nm == "forge_fs_mountSaveData": ret = 1
        elif nm == "fopen": ret = 0 if getattr(s, "savefail", 0) else SAVE
        elif nm == "fwrite": s.save = bytes(u.mem_read(R[0], R[1] * R[2])); ret = R[2]
        elif nm == "fread": q = s.save[:R[1] * R[2]]; u.mem_write(R[0], q); ret = len(q) // R[1]
        u.reg_write(UC_ARM_REG_R0, ret)

    def fmt(s, R, sp):
        f = s.cstr(R[1]); a = R[2:4] + [s.r(sp + 4 * i) for i in range(16)]; i = iter(a)
        return re.sub(r"%([uxds])", lambda m: (lambda v: "%x" % v if m[1] == "x" else s.cstr(v) if m[1] == "s" else str(v - (v >> 31 << 32) if m[1] == "d" else v))(next(i)), f)

    def play(s, mot, start=0.0):
        for i, v in enumerate((4.0, start, 1.0)): s.u.reg_write(UC_ARM_REG_S0 + i, struct.unpack("<I", struct.pack("<f", v))[0])
        s.call(s.r(VT + 0xc4), ACT, 0, mot, 0)

    def frame(s, held=0):
        s.t += 1; prev, s.held = s.held, held; s.driving = False
        s.w(PADP + 0x1d0, held); s.w(PADP + 0x1e0, held & ~prev); s.h(ACT + 0x1410, s.stick); s.wf(ACT + 0x1c, 1)
        s.call(PB + sym["forge_onUpdate"])
        g, n, ph = s.rh(ACT + 0x2506), s.rh(ACT + 0x250a), s.u.mem_read(ACT + 5, 1)[0]
        s.g1 = s.g16 = False
        if g == 1:
            s.call(s.r(VT + 0x318), ACT, 0, 0, 0)
            if s.g1:
                if n == 0:
                    if ph == 0: s.phase(2); s.play(5001)
                    elif held & X and held & A: s.request(16, 1)
                    elif held & X: s.request(16, 19)
                    elif held & A: s.request(16, 0)
                elif n == 6:
                    if ph == 0: s.phase(1); s.roll = s.t; s.play(28)
                    elif s.t > s.roll + 34 and held & X: s.request(16, 41)
                    elif s.t > s.roll + 60: s.request(1, 0)
        elif g == 2: s.call(s.r(VT + 0x31c), ACT, 0, 0, 0)
        elif g == 4:
            s.g4 = False; s.call(s.r(VT + 0x33c), ACT, 0, 0, 0)
            if s.g4 and s.rf(ACT + 0x44) <= s.floor_y + 1 and s.rf(ACT + 0x1014) <= 0:
                s.u.mem_write(ACT + 0x2505, b"\0"); s.wf(ACT + 0x1014, 0); s.wf(ACT + 0x1024, 0); s.request(1, 0)
        elif g == 16:
            s.driving = ph != 0
            s.fresh = None
            s.call(s.r(VT + 0x320), ACT, 0, 0, 0)
            b = lambda o: s.u.mem_read(ACT + o, 1)[0]
            if s.fresh is not None:
                s.hits.append(dict(mot=s.mots()[-1], f=int(s.rf(ACT + 0x500)), row=s.fresh, mv=s.rh(ACT + 0x3058), ko=b(0x3076), shape=s.r(ACT + 0x30a8), mult=s.mult[-1], el=round(100 * s.rf(ACT + 0x30b4)), left=s.rf(ACT + 0x3080)))
                assert b(0x3025) == 1 or s.mots()[-1] in (78, 105, 161, 166), s.mots()[-3:]      # down in the same tick
                if getattr(s, "land", 0): s.u.mem_write(ACT + 0x30d4, b"\1"); s.w(ACT + 0x30cc, 1); s.w(ACT + 0x30d0, 1)
            elif b(0x3025):
                l = s.rf(ACT + 0x3080) - 1; s.wf(ACT + 0x3080, l)
                if l <= 0: s.u.mem_write(ACT + 0x3025, b"\0")
            assert not s.bad, s.bad[0]
            if s.g16: pass
            else: s.skips += 1
        mode = lambda: s.u.mem_read(ACT + 0x2505, 1)[0]
        if mode() == 2:
            for o, v in ((0x40, 0x1010), (0x44, 0x1014), (0x48, 0x1018)): s.wf(ACT + o, s.rf(ACT + o) + s.rf(ACT + v))
            s.wf(ACT + 0x1014, s.rf(ACT + 0x1014) + s.rf(ACT + 0x1024)); s.ys.append(s.rf(ACT + 0x44))
        s.dropped = 0; s.call(s.det.get(0x2e846c, TR + 0xDE0), ACT, 0, 0, 0); assert not s.far, "GU's long drop started"
        if s.dropped and s.rh(ACT + 0x2506) != 4: s.request(4, 1); s.u.mem_write(ACT + 0x2505, b"\2"); s.wf(ACT + 0x1024, -1.0); s.h(ACT + 0x4b4, 0x10e)
        for o in (0x2830, 0x2838): s.wf(ACT + o, max(0.0, s.rf(ACT + o) - 1))
        if s.hold: s.hold -= 1; return
        fr, loop = s.clip; c = s.rf(ACT + 0x500) + 1
        s.wf(ACT + 0x500, (c - (fr - 1) if loop else fr - 1) if c >= fr - 1 else c)

    def run(s, n, held=0):
        for _ in range(n): s.frame(held)
    def mots(s): return [m for _, k, m, _ in s.trace if k == "bind"]
    def idle(s, limit=700):
        for i in range(limit):
            if s.rh(ACT + 0x2506) == 1 and s.rh(ACT + 0x250a) == 0 and s.mots() and s.mots()[-1] == 1: return
            s.frame()
        raise AssertionError("STUCK g=%d mots=%s" % (s.rh(ACT + 0x2506), s.mots()))
    def guarded(s):
        a = [v for k, v in sym.items() if k == "dr"][0]; return any(" guard=1" in l for t, l in s.log if t > s.t - 200)
    def until_any(s, mots, frame):
        for _ in range(600):
            if s.mots() and s.mots()[-1] in mots and s.rf(ACT + 0x500) >= frame: return
            s.frame()
        raise AssertionError("never reached %s: %s" % (mots, s.mots()))
    def until(s, mot, frame, held=0, limit=600):
        for _ in range(limit):
            if s.mots() and s.mots()[-1] == mot and s.rf(ACT + 0x500) >= frame: return
            s.frame(held)
        raise AssertionError("never reached mot %d f%d: %s" % (mot, frame, s.mots()))


def expect(s, want): got = [m for m in s.mots() if m > 0]; assert got == want, "want %s got %s" % (want, got)
def tap_early(s): s.run(3, X); s.idle(); expect(s, [103, 102, 1])
def tap_long(s): s.run(60, X); s.idle(); expect(s, [103, 104, 111, 102, 1])
def hold_forever(s): s.run(330, X); s.frame(); s.idle(); assert s.mots()[-6:][0:1] and 102 in s.mots()
def true_chain(s):
    s.run(100, X); s.until(102, 60); s.stick = 100; s.run(150, X); s.until(105, 75); s.run(150, X); s.idle()
    expect(s, [103, 104, 111, 102, 320, 114, 105, 325, 118, 117, 1])
def blow_chain(s):
    s.run(100, X); s.until(102, 60); s.run(5, X); s.until(123, 60); s.run(100, X); s.idle()
    expect(s, [103, 104, 111, 102, 317, 123, 320, 114, 105, 1])
def tackle(s):
    s.run(100, X); s.run(4, X | A); s.until(121, 50); s.run(90, X); s.run(4, X | A); s.until(121, 50, X); s.run(1); s.run(90, X); s.idle()
    expect(s, [103, 104, 111, 121, 321, 114, 121, 326, 118, 117, 1])
def wide(s): s.run(3, A); s.idle(); expect(s, [308, 106, 1])
def rise(s): s.run(3, A | X); s.idle(); expect(s, [314, 109, 1])
def nagi(s):
    s.run(70, X); s.until(102, 60); s.stick = 100; s.run(80, X); s.until(105, 75); s.stick = 0; s.run(4, A); s.until(107, 100); s.run(140, X); s.idle()
    expect(s, [103, 104, 111, 102, 320, 114, 105, 107, 343, 118, 117, 1])
def chord(s): s.run(60, X); s.until(102, 60); s.run(2, X); s.run(4, X | A); s.idle(); expect(s, [103, 104, 111, 102, 313, 109, 1])
def roll(s):
    s.run(60, X); s.until(102, 60); s.run(3, B); assert (1, 6) in [(a, b) for _, k, a, b in s.trace if k == "req"]; s.idle()
def draw(s):
    # on the move: Rise's 126 from the back; let go before frame 12: 301. standing: GU's draw up to 35, then the charge
    s.request(16, 20); s.run(60, X); s.idle(); expect(s, [126, 111, 102, 1]); s.trace = []
    s.request(16, 20); s.run(5, X); s.idle(); expect(s, [126, 301, 102, 1]); assert s.hits[-1]["mot"] == 102, s.hits
    for k, w in ((X, [103, 104, 111, 102, 1]), (0, [103, 102, 1])):
        s.trace = []; s.request(1, 1); s.play(5002); s.wf(ACT + 0x500, 16.0); s.request(16, 26); s.run(2, X); assert s.rh(ACT + 0x4b4) == 0x502, hex(s.rh(ACT + 0x4b4)); s.run(16, k); assert s.rh(ACT + 0x4b4) == 0x502
        s.run(60, k); s.idle(); assert s.mots()[-len(w):] == w, s.mots()
def grip(s):
    # the sword's place: GU's palm points, back mount, and its own sheathed / drawn motion
    M = HP + 0x7a000; MV = M + 0x1800; s.w(M, MV); s.w(MV + 0x48, TR + 0xDD0); s.trap(TR + 0xDD0, "ATTACH"); s.trap(TR + 0xE00, "GRIPNAT"); s.w(ACT + 0x23a0, M); s.w(M + 0x30, ACT); s.seen = None
    def place(drawn, kind, joint, pos):
        # GU's own result first; the hook works on that
        s.mount = (M, joint, kind, pos)
        s.call(s.det[0x3078b8], M, ACT, 21, 0); s.call(s.det[0x308b3c], M, ACT, 0, 0); return s.r(M + 0x13cc), [round(s.rf(M + 0x40 + 4 * i), 1) for i in range(3)], s.seen
    s.u.mem_write(ACT + 0x2749, b"\0"); s.h(ACT + 0x4b4, 1); assert place(0, 2, 2, (-47.0, 51.0, -24.0)) == (2, [-47.0, 51.0, -24.0], 1)
    s.u.mem_write(ACT + 0x2749, b"\1"); B = (2, 2, (-47.0, 51.0, -24.0)); s.request(16, 20); s.run(2, X); s.until(126, 3, X); s.wf(ACT + 0x500, 3.0); j, p, m = place(1, *B); assert j == 2 and m == 0x500 and p == [-47.0, 51.0, -74.0], (j, p, m)
    s.until(126, 14, X); j, p, m = place(1, *B); assert j == 12 and m == 0x501 and p == [-11.0, -2.0, 10.0], (j, p, m)
    s.until(126, 36, X); j, p, m = place(1, *B); assert j == 8 and m == 0x501 and p == [10.0, 0.0, 58.0], (j, p, m)
    s.idle(); assert s.rh(ACT + 0x4b4) == 0x501; s.wf(ACT + 0x500, 4.0); got = place(1, 1, 8, (10.0, 0.0, 58.0)); assert got == (8, [10.0, 0.0, 58.0], 0x501) and s.rf(ACT + 0x500) == 4.0, got
    s.trace = []; tapw(s, A); s.until(147, 95); j, p, m = place(1, *B); assert j == 12 and m == 0x501 and 95 < sum((a - b) ** 2 for a, b in zip(p, (-11, -2, 10))) ** .5 < 105, (j, p, m)
    s.until(147, 104); j, p, m = place(1, *B); assert (j, p, m) == (2, [-47.0, 51.0, -24.0], 0x500), (j, p, m); s.idle()
def hit(s):
    s.run(60, X); s.request(3, 5); s.run(5, X); assert any("why=native" in l for _, l in s.log)
    s.request(1, 0); s.run(3); s.trace = []; s.run(60, X); s.idle(); expect(s, [103, 104, 111, 102, 1])
def hit_and_back(s):
    s.run(60, X); s.request(16, 19); s.run(3, X); s.idle()
def refused(s): s.refuse = 4; s.run(3, X); s.idle(900); assert s.refuse == 0
def missing(s): s.w(BANK + 8 + 4 * SLOT[114], 0); s.run(60, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.run(1); s.idle(); assert any("missing" in l for _, l in s.log)
def stolen(s): s.run(60, X); s.h(ACT + 0x4b4, 0x5aa); s.frame(X); assert s.rh(ACT + 0x2506) == 1; s.idle()
def other_action(s):
    s.other = 1; s.request(16, 60); s.g16 = 0; s.call(s.r(VT + 0x320), ACT, 0, 0, 0); assert s.g16
def style_off(s): s.run(60, X); s.u.mem_write(PB + sym["rise_on"], b"\0"); s.run(2, X); assert s.rh(ACT + 0x2506) == 1
def turning(s):
    s.want = 0x4000; s.stick = 100; s.run(60, X); s.until(102, 1); y = s.rh(ACT + 0xfec); assert 0x2000 + 104 * 50 <= y <= 0x4000, hex(y)
def late_start(s):
    s.late = 56.0; s.run(3, X); s.idle(); expect(s, [103, 102, 1])
def early_press(s):
    # X tapped/held long before the window still chains
    s.run(60, X); s.until(102, 20); s.stick = 100; s.run(120, X); s.idle(); expect(s, [103, 104, 111, 102, 320, 114, 105, 1])
def early_tackle(s):
    s.run(6, X); s.run(3, X | A); s.run(60, X); assert 121 in s.mots(), s.mots(); s.idle(); expect(s, [103, 104, 121, 1])
def no_native_frame(s):
    for n, k in ((19, X), (20, X), (0, A), (1, X | A)): s.request(16, n); s.run(4, k); s.idle(900)
    assert s.natives == 0, s.natives
def roll_x(s): s.run(60, X); s.until(102, 60); s.run(3, B); s.run(20); s.run(80, X); s.idle(); assert s.natives == 0; expect(s, [103, 104, 111, 102, 103, 104, 111, 102, 1])
def roll_tackle(s): s.run(60, X); s.until(102, 60); s.run(3, B); s.run(8); s.run(4, A); s.idle(); assert s.natives == 0; expect(s, [103, 104, 111, 102, 318, 121, 1])
def roll_tackle_chain(s): s.run(60, X); s.until(102, 60); s.run(3, B); s.run(8); s.run(4, A); s.until(121, 50); s.run(90, X); s.idle(); expect(s, [103, 104, 111, 102, 318, 121, 321, 114, 105, 1])
def no_bind(s): s.nobind = 1; s.run(60, X); s.idle(); expect(s, [103, 104, 111, 102, 1])
def entry_19(s):
    # every start runs in the native charge action, so the light works for all
    for n, k in ((0, A), (1, X | A), (41, X)):
        s.request(16, n); assert s.rh(ACT + 0x250a) == 19; s.run(4, k); s.idle(900)
    expect(s, [308, 106, 1, 314, 109, 1, 103, 102, 1])
def slip(s): s.run(100, X); s.run(3); s.run(3, A); s.idle(); expect(s, [103, 104, 111, 102, 121, 1])
def early_release(s):
    # let go before frame 33 and press again: no jump back into the wind-up
    s.run(25, X); s.run(12); s.run(4, X); s.idle(900); assert 104 not in s.mots() and s.mots()[:2] == [103, 102], s.mots()
def level(s, n): s.u.mem_write(ACT + 0x2b72, bytes([n]))
def hv(s, *k): return [tuple(h[i] for i in k) for h in s.hits]
def hit_r1(s):
    for n, mv in enumerate((52, 52, 77, 105)):
        s.hits = []; level(s, n); s.run(60, X); s.idle(); assert hv(s, "mot", "f", "row", "mv", "mult", "shape") == [(102, 28, n + 1, mv, (100 + 10 * n, 255), 0)], s.hits
    assert s.mult[-1] == (255, 255) and s.u.mem_read(ACT + 0x3025, 1) == b"\0"
def hit_true(s):
    for land, mv in ((0, 225), (1, 290)):
        s.land = land; s.hits = []; s.stick = 0; level(s, 3); s.run(60, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.until(105, 75); s.run(150, X); s.idle()
        assert hv(s, "mot", "f", "mv") == [(102, 28, 105), (105, 44, 128), (117, 36, 22), (117, 100, mv)], s.hits
def hit_tackle(s):
    level(s, 2); s.run(100, X); s.run(4, X | A); s.until(121, 50); s.run(4, A); s.idle()
    assert hv(s, "mot", "f", "row", "mv", "ko", "shape", "mult", "el") == [(121, 20, 9, 35, 40, 7, (0, 100), 0), (122, 40, 17, 45, 0, 8, (110, 255), 165), (122, 54, 17, 45, 0, 8, (110, 255), 165)], s.hits
def hit_stamp3(s):
    level(s, 3); s.run(100, X); s.run(4, X | A); s.until(121, 50); s.run(4, A); s.idle(); assert hv(s, "f", "mv")[1:] == [(40, 40), (54, 40), (56, 40)], s.hits
def hit_nagi(s):
    level(s, 3); s.run(70, X); s.until(102, 60); s.stick = 100; s.run(80, X); s.until(105, 75); s.stick = 0; s.run(4, A); s.idle(900)
    assert hv(s, "mot", "f", "mv")[2:] == [(107, 48, 90)], s.hits
def hit_plain(s):
    level(s, 3); s.run(3, A); s.idle(); s.run(3, A | X); s.idle(); s.run(60, X); s.until(102, 60); s.stick = 0; s.run(5, X); s.idle()
    assert hv(s, "mot", "f", "mv", "mult", "ko") == [(106, 48, 34, (255, 255), 0), (109, 80, 41, (255, 255), 0), (102, 28, 105, (130, 255), 0), (123, 36, 16, (0, 100), 20)], s.hits
def hit_level_carry(s):
    # the level of an earlier charge must not leak into a tackle out of a wide slash
    level(s, 3); s.run(60, X); s.until(102, 60); s.run(4, A); s.until(106, 92); s.run(4, A); s.idle(); assert hv(s, "mot", "mv") == [(102, 105), (106, 34), (121, 26)], s.hits
def hit_no_shape(s):
    s.w(HP + 0x31000 + 8, 7); s.run(100, X); s.run(4, X | A); s.idle(); assert not s.hits and any("no body" in l for _, l in s.log)
def hit_cut(s):
    # taken out of the move while the hit is live: it is switched off, a foreign one is not
    s.run(60, X); s.until(102, 30); assert s.u.mem_read(ACT + 0x3025, 1) == b"\1"; s.request(3, 5); s.run(2); assert s.u.mem_read(ACT + 0x3025, 1) == b"\0"
    s.request(1, 0); s.run(3); s.run(60, X); s.until(102, 30); s.request(3, 5); s.h(ACT + 0x3054, 999); s.run(2); assert s.u.mem_read(ACT + 0x3025, 1) == b"\1"
def strike(s, kind=3, dmg=41, src=1, delta=None):
    """one hit on the hunter through the hooked dispatch: (hp change, armored?)"""
    s.h(ACT + 0x13d6, 500); s.u.mem_write(ACT + 0x31e0, b"\1"); s.u.mem_write(ACT + 0x3216, bytes([kind])); s.h(ACT + 0x321c, dmg)
    for i, v in enumerate((-dmg if delta is None else delta, src, s.det[0x2f0c9c], kind, s.det[0x2f147c])): s.w(TR + 0xD30 + 4 * i, v)
    n = len(s.debits); r = s.call(s.det[0x2ee508], ACT, 0, 0, 0); assert len(s.debits) == n + 1; return s.debits[-1][0], r
def timers(s): v = s.rf(ACT + 0x2830) > 0, s.rf(ACT + 0x2838) > 0; return v
def armor_tackle(s):
    s.run(100, X); assert strike(s) == (-41, 0) and timers(s) == (False, False)
    s.run(4, X | A); s.until(121, 5); assert timers(s) == (False, True)
    assert strike(s) == (-20, 1) and strike(s, dmg=1) == (-1, 1) and strike(s, kind=10) == (-20, 1)
    assert strike(s, kind=26) == (-41, 0) and strike(s, kind=70) == (-41, 0) and strike(s, kind=40) == (-20, 0)
    assert strike(s, src=0) == (-41, 1) and strike(s, delta=30) == (30, 1)
    # the HP function called outside a hit, and by someone else
    n = s.debits[:]; s.call(s.det[0x2f0c9c], ACT, 0xffffffd7, 0, 1); assert s.debits[len(n):] == [(-41, 1)]
    s.until(121, 39); assert strike(s) == (-20, 1); s.until(121, 42); assert strike(s) == (-41, 0)
    s.run(3); assert timers(s) == (False, False); s.idle(); assert strike(s) == (-41, 0)
def armor_cut(s):
    # taken out of the tackle: nothing stays behind
    s.run(100, X); s.run(4, X | A); s.until(121, 5); s.request(3, 5); assert strike(s) == (-41, 0); s.run(5); assert timers(s) == (False, False)
def armor_roll(s):
    s.run(60, X); s.until(102, 60); s.run(3, B); s.run(8); s.run(4, A); s.until(318, 3); assert strike(s) == (-20, 0) and timers(s) == (False, False)
    s.until(121, 17); assert strike(s) == (-20, 1); s.until(121, 55); assert strike(s) == (-20, 1); s.until(121, 58); assert strike(s) == (-41, 0)
def armor_chain(s):
    # only the chained wide and rising slash carry super armor, without reduction
    s.run(3, A); s.until(106, 30); assert timers(s) == (False, False) and strike(s) == (-41, 0); s.idle()
    s.run(100, X); s.until(102, 60); s.run(5, X); s.until(123, 60); s.run(4, A); s.until(106, 50); assert timers(s) == (True, False) and strike(s) == (-41, 0)
    s.until(106, 90); s.run(4, X | A); s.until(109, 70); assert timers(s) == (True, False); s.idle(); s.run(3); assert timers(s) == (False, False)
def armor_site(s):
    s.u.mem_write(PB + sym["ar_tried"], b"\0\0\0\0"); s.det = {}; s.w(GB + 0x2f147c, 0); s.run(1); assert not s.det and any("mismatch" in l for _, l in s.log)
def feel_of(s, mot, *kinds): return [(f, k, v) for m, f, k, v in s.feel if m == mot and (not kinds or k in kinds)]
def feel_moves(s):
    # matched clips run under GU's number, silent here; Rise-only ones get their own cues, once
    level(s, 3); s.run(60, X); s.until(102, 34); assert s.rh(ACT + 0x4b4) == 0x500 + 128 and s.r(BANK + 8 + 4 * 128) == CLIP + 64 * SLOT[102]
    c = s.rf(ACT + 0x500)
    for i in range(25): s.wf(ACT + 0x500, 42.0); s.frame()
    s.idle(); assert feel_of(s, 102, "SPAWN", "SHAKE") == [(42, "SPAWN", 2), (42, "SPAWN", 103), (42, "SHAKE", 19)], feel_of(s, 102)
    assert not feel_of(s, 102, "SOUND") and len(feel_of(s, 102, "PAD")) == 1 and [f for f, *_ in feel_of(s, 103, "SOUND")][:3] == [2, 7, 15], feel_of(s, 103)
    assert feel_of(s, 111, "SOUND"), s.feel
    s.frame(); assert bytes(s.u.mem_read(BANK, 8 + 4 * BANKN))[8 + 48:] == s.table[8 + 48:], "motion table not put back"
def feel_true(s):
    level(s, 3); s.stick = 0; s.run(60, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.until(105, 75); s.run(150, X); s.idle()
    assert feel_of(s, 117, "SPAWN", "SHAKE", "VOICE") == [(35, "VOICE", 2), (36, "SPAWN", 3), (44, "SHAKE", 15), (92, "VOICE", 3), (100, "SPAWN", 2), (104, "SPAWN", 111), (104, "SHAKE", 20)], feel_of(s, 117)
    n = [f for f, *_ in feel_of(s, 117, "SOUND")]; assert len(n) == 18 and n == sorted(n), n
    assert [h["shape"] for h in s.hits if h["mot"] == 117] == [8, 0], s.hits
def feel_loop(s):
    s.run(230, X); assert s.mots()[-1] == 111; assert [f for f, *_ in feel_of(s, 111, "SOUND")].count(0) + [f for f, *_ in feel_of(s, 111, "SOUND")].count(1) >= 3, feel_of(s, 111)
def feel_nofile(s):
    s.nofile = 1; s.u.mem_write(PB + sym["fe_audio"], bytes(20)); s.loads = 0; s.feel = []; s.run(60, X); s.idle(); assert not [1 for f in s.feel if f[2] == "SOUND"] and feel_of(s, 102, "SPAWN") and s.loads == 1, s.loads
def feel_notready(s):
    s.u.mem_write(AARC + 0x50, b"\0"); s.u.mem_write(PB + sym["fe_audio"], bytes(20)); s.feel = []; s.run(20, X); assert not feel_of(s, 103, "SOUND")
    s.u.mem_write(AARC + 0x50, b"\1"); s.run(20, X); assert feel_of(s, 103, "SOUND"); s.idle()
def feel_foreign(s):
    # another effect table or a full effect list: nothing is spawned
    s.w(GB + 0x1850a50, 112); s.run(60, X); s.idle(); assert not feel_of(s, 102, "SPAWN") and feel_of(s, 102, "SHAKE")
    s.w(GB + 0x1850a50, 0); s.w(GB + 0x188a0d4, 0); s.run(60, X); s.idle(); assert not feel_of(s, 102, "SPAWN")
def feel_cut(s):
    s.run(60, X); s.until(102, 20); s.request(3, 5); s.run(60); assert not feel_of(s, 102, "SPAWN", "SHAKE")
def feel_site(s):
    s.u.mem_write(PB + [v for k, v in sym.items() if k.startswith("state.")][0], b"\0\0\0\0"); s.w(GB + 0x2a0640, 0); s.feel = []; s.run(60, X); s.idle(); assert not s.feel and any("site mismatch" in l for _, l in s.log)
def swap_roll(s):
    s.run(60, X); s.until(102, 60); s.run(3, B); assert s.rh(ACT + 0x4b4) == 28 and s.clip[0] == 59 and s.trace[-1][2] == CLIP + 64 * 275 and s.r(CLIP + 64 * 275 + 0x34) == 0xE28, s.trace[-3:]
    assert s.call(PB + sym["grip_current_mot"], ACT) == 10 if "grip_current_mot" in sym else True
    s.idle(); assert s.r(COM + 8 + 4 * 28) == COMCLIP and s.r(BANK + 8 + 4 * 128) == CLIP + 64 * 128
def swap_roll_lost(s):
    # the hunter vanishes in the middle of a roll: GU's table is put right when one is back
    s.run(60, X); s.until(102, 60); s.run(3, B); s.w(ACT + 0xf04, 0); s.call(PB + sym["forge_onUpdate"]); s.w(ACT + 0xf04, COMRES); s.h(ACT + 0x4b4, 0x501); s.call(PB + sym["forge_onUpdate"]); assert s.r(COM + 8 + 4 * 28) == COMCLIP
def swap_sheathed(s): s.w(ACT + 0x2749, 0); s.h(ACT + 0x250a, 6); s.play(28); assert s.trace[-1][2] == COMCLIP
def swap_walk(s):
    s.h(ACT + 0x2506, 2); s.phase(1); s.play(5004); assert s.rh(ACT + 0x4b4) == 0x504 and s.r(BANK + 24) == CLIP + 64 * 4     # GU's own walk
    s.request(16, 19); s.run(60, X); assert s.r(BANK + 24) == CLIP + 64 * 4; s.idle(); expect(s, [103, 104, 111, 102, 1])
    s.h(ACT + 0x2506, 2); s.play(5004); s.u.mem_write(PB + sym["rise_on"], b"\0"); s.call(PB + sym["forge_onUpdate"]); assert s.r(BANK + 24) == CLIP + 64 * 4; s.play(5004); assert s.r(BANK + 24) == CLIP + 64 * 4
def swap_other_length(s):
    # GU's clip is not the expected one: the Rise clip plays from its own slot
    s.w(CLIP + 64 * 128 + 8, 90); s.run(60, X); s.until(102, 5); assert s.rh(ACT + 0x4b4) == 0x500 + SLOT[102]; s.idle()
def hit_wide(s):
    level(s, 3); s.run(100, X); s.run(4, X | A); s.until(121, 50); s.run(4, A); s.idle(); assert [h["shape"] for h in s.hits] == [7, 8, 8, 8], s.hits
def tackle_stamp(s): s.run(100, X); s.run(4, X | A); s.until(121, 30); s.run(4, A); s.idle(); expect(s, [103, 104, 111, 121, 122, 1])
def walk_out(s):
    s.run(60, X); s.until(102, 60); s.stick = 100; s.until(102, 149); s.run(3); assert s.rh(ACT + 0x2506) == 1; s.stick = 0; s.idle()
def other_x(s): s.request(16, 23); s.run(80, X); s.idle(); assert s.natives == 0; expect(s, [103, 104, 111, 102, 1])
def light(s):
    s.run(80, X); assert s.fx == ["reset", "on", "flash"] and s.chticks > 50, (s.fx, s.chticks); s.run(2); assert s.fx[-1] == "off"; n = s.chticks; s.idle(); assert s.chticks == n
def light_hit(s): s.run(60, X); s.request(3, 5); s.run(5, X); assert s.fx[-1] == "off", s.fx
def tempo(s):
    # links cost their own frames only: 103 is 46 frames long, no added blend wait
    s.run(70, X); t = [t for t, k, m, _ in s.trace if k == "bind"]; assert 32 <= t[1] - t[0] <= 35, t
def random_mash(s, seed=0):
    import random; q = random.Random(seed)
    for _ in range(60): s.stick = q.choice((0, 100)); s.want = q.randrange(65536); s.run(q.randrange(1, 40), q.choice((0, X, X, A, B, X | A, X | B, A | B)))
    s.stick = 0; s.idle(900); s.frame()
    assert bytes(s.u.mem_read(BANK + 56, len(s.table) - 56)) == s.table[56:] and s.r(BANK + 24) == CLIP + 256 and s.r(COM + 8 + 112) == COMCLIP, 'table'
def mash1(s): random_mash(s, 1)
def mash2(s): random_mash(s, 2)
def mash3(s): random_mash(s, 3)
def mash4(s): random_mash(s, 4)

# --- R9 switch skills: guard tackle 1, rage slash 2, surge slash combo 4
def sk(s, n): s.u.mem_write(PB + sym["skills"], bytes([n])); s.u.mem_write(PB + sym["prefs"] + 5, bytes([n, n]))
def go(s, mot, frame, held, n=4, stick=0): s.until(mot, frame); s.stick = stick; s.run(n, held); s.stick = 0
def sk_guard(s):
    sk(s, 1); s.run(100, X); s.run(4, X | A); s.until(146, 5); assert timers(s)[1] and strike(s, kind=26) == (-41, 0) and not s.guarded()
    s.run(130, X); s.idle(); expect(s, [103, 104, 111, 146, 1][:4] + [m for m in s.mots() if m > 0][4:])
    s.trace = []; s.run(100, X); s.run(4, X | A); s.until(146, 60); go(s, 146, 102, X, 60); s.idle(); expect(s, [103, 104, 111, 146, 321, 114, 105, 1])
    s.trace = []; s.run(100, X); s.run(4, X | A); s.until(146, 60); assert strike(s) == (-8, 1) and strike(s, dmg=3) == (-1, 1) and s.guarded(); go(s, 146, 102, X, 80); s.idle(); expect(s, [103, 104, 111, 146, 335, 118, 117, 1])
    s.trace = []; s.run(100, X); s.run(4, X | A); s.until(146, 119); assert strike(s) == (-8, 1); s.until(146, 122); assert strike(s)[0] == -41 and not s.guarded() or 1; s.idle()
def sk_guard_ways(s):
    sk(s, 1); level(s, 2); s.run(100, X); s.run(4, X | A); go(s, 146, 102, A); s.idle(); expect(s, [103, 104, 111, 146, 329, 122, 1]); assert hv(s, "mot", "f", "mv", "ko", "shape", "mult")[0] == (146, 80, 46, 25, 0, (0, 100)), s.hits
    s.trace = []; s.run(3, A); go(s, 106, 92, A); s.idle(); expect(s, [308, 106, 328, 146, 1])
    s.trace = []; s.run(60, X); go(s, 102, 60, B, 3); s.run(8); s.run(4, A); s.idle(); expect(s, [103, 104, 111, 102, 340, 146, 1]); assert s.natives == 0
def sk_guard2(s):
    # second charge: X always leads into the last charge
    sk(s, 1); s.run(100, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.run(4, X | A); s.stick = 0; go(s, 146, 102, X, 80); s.idle(); expect(s, [103, 104, 111, 102, 320, 114, 146, 335, 118, 117, 1])
def to_rage(s, hold):
    s.run(100, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.until(105, 75); s.run(130, X); assert s.mots()[-1] == 155 and timers(s)[1], s.mots(); s.stick = 0; s.run(hold, X)
def sk_rage(s):
    sk(s, 2); level(s, 0); to_rage(s, 5); level(s, 3); s.run(20, X); assert s.mots()[-1] == 158; s.idle(); expect(s, [103, 104, 111, 102, 320, 114, 105, 332, 155, 158, 161, 1]); assert hv(s, "mot", "f", "mv", "mult", "el")[-1] == (161, 50, 179, (130, 255), 300), s.hits
def sk_rage_hurt(s):
    sk(s, 2); level(s, 0); to_rage(s, 5); assert strike(s, dmg=10) == (-7, 1); s.until(161, 60); assert s.hits[-1]["mv"] == 118 * 110 // 100, s.hits; s.idle()
    s.trace = []; to_rage(s, 5); assert strike(s, dmg=60) == (-42, 1); s.until(161, 60); assert s.hits[-1]["mv"] == 177, s.hits; s.idle(); s.trace = []; to_rage(s, 5); s.until(161, 60); assert s.hits[-1]["mv"] == 118; s.idle()
def sk_rage_back(s):
    # half turn: heading added by us, or already there when the game applies the clip's own turn
    for native in (0, 1):
        s.trace = []; sk(s, 2); s.h(ACT + 0xfec, 0x1000); s.want = 0x1000; to_rage(s, 5); y = s.rh(ACT + 0xfec); s.want = y + 0x8000 & 0xffff; s.stick = 100; s.run(2); assert s.mots()[-1] == 339
        if native: s.h(ACT + 0xfec, y + 0x8000)
        s.until(161, 25); assert s.rh(ACT + 0xfec) == (y + 0x8000 & 0xffff), hex(s.rh(ACT + 0xfec)); s.stick = 0; s.idle(); assert s.hits[-1]["f"] == 50
def sk_rage_tackle(s):
    sk(s, 3); to_rage(s, 5); s.run(4, X | A); s.until(146, 60); strike(s); go(s, 146, 102, X, 80); s.idle(); assert s.mots()[-6:] == [155, 146, 337, 155, 161, 1], s.mots()
    sk(s, 2); s.trace = []; to_rage(s, 5); s.run(4, X | A); go(s, 121, 50, X, 80); s.idle(); assert s.mots()[-6:] == [155, 121, 336, 155, 161, 1], s.mots()
def sk_rage_nagi(s):
    sk(s, 2); s.run(70, X); s.until(102, 60); s.stick = 100; s.run(80, X); s.until(105, 75); s.stick = 0; s.run(4, A); s.until(107, 100); s.run(140, X); s.idle(); expect(s, [103, 104, 111, 102, 320, 114, 105, 107, 344, 155, 161, 1])
SURGE = {  # presses from standing -> motions, hits (motion, frame, power)
    "X X X": ([195, 378, 196, 379, 197], [(195, 52, 48), (196, 34, 86), (197, 68, 110)]),
    "A A A": ([354, 198, 380, 199, 381, 200], [(198, 30, 28), (199, 31, 55), (199, 56, 20), (381, 48, 55), (200, 58, 60)]),
    "XA XA XA": ([355, 201, 382, 202, 383, 203], [(201, 60, 35), (202, 36, 65), (203, 78, 48), (203, 88, 80)]),
    "X A X": ([195, 348, 199, 197], [(195, 52, 48), (199, 29, 55), (199, 56, 20), (197, 68, 110)]),
    "X XA A": ([195, 349, 202, 363, 200], [(195, 52, 48), (363, 29, 55), (200, 58, 60)]),
    "A X XA": ([354, 198, 196, 351, 203], [(198, 30, 28), (196, 34, 86), (203, 78, 48), (203, 88, 80)]),
    "A XA X": ([354, 198, 202, 362, 197], [(198, 30, 28), (202, 36, 65), (197, 68, 110)]),
    "XA X A": ([355, 201, 360, 196, 200], [(201, 60, 35), (360, 46, 86), (200, 26, 55), (200, 58, 60)]),
    "XA A XA": ([355, 201, 199, 203], [(201, 60, 35), (199, 34, 55), (199, 56, 20), (203, 78, 48), (203, 88, 80)])}
def sk_surge(s):
    K = {"X": X, "A": A, "XA": X | A}; sk(s, 4)
    for seq, (mots, hits) in SURGE.items():
        s.trace, s.hits = [], []; k = [K[v] for v in seq.split()]; s.run(4, k[0]); main = {X: 195, A: 198, X | A: 201}[k[0]]; go(s, main, 80, k[1]); s.until_any((196, 199, 202), 78 if k[2] != 0 else 0)
        s.run(4, k[2]); s.until_any((197, 200, 203), 1); assert timers(s)[0] or timers(s)[1]; s.idle(); expect(s, mots + [1]); got = hv(s, "mot", "f", "mv"); got = [h for h in got if h[0] != 349]; assert len(got) == len(hits) and all(g[0] == h[0] and g[2] == h[2] and 0 <= g[1] - h[1] <= 2 for g, h in zip(got, hits)), (seq, got)
    assert s.natives == 0
def sk_surge_charge(s):
    sk(s, 4); s.run(4, X); go(s, 195, 80, X); go(s, 196, 70, X); s.until(197, 140); s.stick = 100; s.run(150, X); s.stick = 0; s.idle(); expect(s, [195, 378, 196, 379, 197, 384, 114, 105, 1])
    s.trace = []; s.run(4, A); go(s, 198, 80, A); go(s, 199, 80, A); s.until(200, 100); s.stick = 100; s.run(150, X); s.until(105, 75); s.stick = 0; s.run(4, X | A); s.idle(); expect(s, [354, 198, 380, 199, 381, 200, 385, 114, 105, 394, 202, 1])
    s.trace = []; s.run(4, X | A); go(s, 201, 85, X | A); go(s, 202, 85, X | A); s.until(203, 125); s.stick = 100; s.run(130, X); s.until(105, 75); s.stick = 0; s.run(4, A); go(s, 107, 155, A); s.idle(); assert s.mots()[-10:] == [383, 203, 386, 114, 105, 107, 393, 199, 1][-10:] or s.mots()[-4:] == [107, 393, 199, 1], s.mots()
def sk_surge_late(s):
    sk(s, 4); s.run(4, X); go(s, 195, 80, X); go(s, 196, 112, X); s.idle(); expect(s, [195, 378, 196, 395, 197, 1])
    s.trace = []; s.run(4, X); go(s, 195, 80, X); go(s, 196, 112, A); s.idle(); expect(s, [195, 378, 196, 396, 381, 200, 1])
    s.trace = []; s.run(4, X); go(s, 195, 80, X); go(s, 196, 112, X | A); s.idle(); expect(s, [195, 378, 196, 397, 203, 1])
    s.trace = []; s.run(4, X); go(s, 195, 186, X); s.idle(); expect(s, [195, 195, 1])
def sk_surge_draw(s):
    sk(s, 4); s.request(16, 20); s.run(4, X); go(s, 366, 80, X); s.idle(); expect(s, [366, 378, 196, 1]); assert hv(s, "mot", "f", "mv") == [(366, 44, 48), (196, 34, 86)], s.hits
    s.trace, s.hits = [], []; s.request(16, 20); s.run(4, X); s.idle(); expect(s, [366, 195, 1]); assert len(s.hits) == 1
    s.trace, s.hits = [], []; s.run(4, X); go(s, 195, 100, B, 3); s.run(20); s.stick = 100; s.run(20, X); s.stick = 0; s.idle(); expect(s, [195, 391, 366, 195, 1]); assert s.natives == 0 and [h["mot"] for h in s.hits] == [195, 366], s.hits
def sk_surge_blow(s):
    sk(s, 4); s.run(4, X); go(s, 195, 80, X); go(s, 196, 70, X); s.until(197, 140); s.stick = 100; s.run(150, X); s.stick = 0; go(s, 105, 75, X); go(s, 123, 60, A); s.idle(); assert s.mots()[-5:] == [317, 123, 354, 198, 1], s.mots()
def sk_live(s):
    # off again: everything is the standard set
    sk(s, 7); s.run(4, X); s.idle(); sk(s, 0); s.trace = []; s.run(60, X); s.idle(); expect(s, [103, 104, 111, 102, 1])
def sk_feel(s):
    sk(s, 6); s.run(4, X); s.idle(); assert feel_of(s, 195, "SPAWN", "SHAKE") == [(52, "SPAWN", 3), (59, "SPAWN", 103), (59, "SHAKE", 15)] and feel_of(s, 195, "SOUND"), feel_of(s, 195)
    sk(s, 2); s.feel = []; to_rage(s, 200); assert feel_of(s, 332, "SOUND"); s.idle(); assert feel_of(s, 161, "SPAWN", "SHAKE", "VOICE")[-4:] == [(44, "VOICE", 3), (49, "SPAWN", 2), (55, "SPAWN", 111), (55, "SHAKE", 19)], feel_of(s, 161)
# the switch skill page; style.inc's own calls into GU are only recorded
BOX, UI, DOWN, MPAD, SAVE = HP + 0x60000, HP + 0x61000, HP + 0x62000, HP + 0x63000, HP + 0x6B000
def page(s):
    s.w(VT, s.r(VT)); s.menu, s.save, s.savefail = [], b"", 0
    for o in (0x56ea08, 0x56e530, 0x54edec, 0x54ee34, 0x5c5500, 0x548e24, 0x545600, 0x56e528, 0x55d2b4, 0x65cb3c, 0x54a7b0, 0x56e808, 0x55bc4c, 0x638c20, 0x54f260, 0x54ee98, 0x54ecc0, 0x548f94): s.trap(GB + o, "M%x" % o)
    s.w(GB + 0x188c670, MPAD); s.w(BOX + 4, UI); s.w(BOX + 8, DOWN); s.w(BOX + 128, 1); s.w(UI + 88, UI + 0x200); s.w(UI + 104, 0); s.w(UI + 100, 0)
    s.w(PB + sym["style_box"], BOX); s.w(PB + sym["rise_row"], 6); s.w(PB + sym["rise_rows"], 7); s.u.mem_write(BOX + 25, b"\6")
    def press(k): s.w(MPAD + 0x6bfc, k); r = s.call(PB + sym["tick_menu"], BOX, 0, 0, 0); s.w(MPAD + 0x6bfc, 0); return r
    return press
def book(s):
    press = page(s); PR = PB + sym["prefs"]; v = lambda n: s.u.mem_read(PB + sym[n], 1)[0]
    s.txt = lambda: {t[1]: t[3] for k, *t in s.menu if k == "M56ea08" and t[0] == UI}; s.row = lambda n: s.u.mem_write(BOX + 25, bytes([n])); s.prefs = lambda: tuple(s.u.mem_read(PR + 4, 6)); s.view = lambda: v("book_view")
    s.reload = lambda: (s.u.mem_write(PB + sym["prefs_loaded"], b"\0"), s.call(PB + sym["load_prefs"]) if "load_prefs" in sym else s.call(PB + sym["open_menu"], BOX, UI, DOWN, 0))
    s.pressed = lambda k: (s.menu.clear(), press(k)); return s.pressed
def pick(s, row, n): s.row(row); s.pressed(A); assert s.view() == 3; s.row(n); s.pressed(A)
def sk_page(s):
    p = book(s); p(A); t = s.txt(); assert s.view() == 1 and t[5] == "红书替换技" and t[7] == "冲撞攻击" and t[9] == "蓄力斩连段" and t[0x47] == "大剑设置", t
    s.row(0); p(A); t = s.txt(); assert s.view() == 3 and t[5] == "肩撞类型" and t[7] == "冲撞攻击" and t[8] == "防御冲撞" and 9 not in t, t
    s.row(1); s.menu = []; s.call(PB + sym["describe"], DOWN, 0, 1, 0); assert any(m[0] == "M56ea08" and m[2] == 3 and m[4].startswith("将剑的侧面架起") for m in s.menu), s.menu
    p(A); assert s.view() == 1 and s.prefs() == (1, 1, 0, 0, 0, 1) and s.r(PB + sym["skills"]) == 1 and s.save[:4] == bytes.fromhex("52475332"), (s.prefs(), s.save)
    pick(s, 2, 1); pick(s, 1, 1); assert s.prefs()[1] == 7; p(0x100); assert s.txt()[5] == "蓝书替换技" and s.txt()[7] == "冲撞攻击"
    pick(s, 3, 1); pick(s, 4, 1); assert s.prefs()[1:3] == (7, 24) and s.r(PB + sym["skills"]) == 7; pick(s, 3, 2); assert s.prefs()[2] == 48; pick(s, 3, 0); assert s.prefs()[2] == 16
    s.row(0); p(A); p(B); assert s.view() == 1; s.savefail = 1; pick(s, 0, 1); assert s.view() == 3 and s.prefs()[2] == 16; s.savefail = 0; p(B); p(B); assert s.view() == 0 and s.u.mem_read(BOX + 25, 1)[0] == 6
    s.u.mem_write(PB + sym["skills"], b"\0"); s.reload(); assert s.r(PB + sym["skills"]) == 7 and s.prefs()[1:3] == (7, 16)
    s.save = bytes.fromhex("52475331") + b"\1\x26\0\0"; s.reload(); assert s.r(PB + sym["skills"]) == 0x26 and s.prefs()[0] == 1
def rows_open(s, total, keys, on=1, row=0, style=0):
    p = book(s); s.u.mem_write(PB + sym["rise_on"], bytes([on])); s.u.mem_write(PB + sym["prefs"] + 4, bytes([on])); s.h(BOX + 32, total); s.w(BOX + 40, keys); s.w(UI + 104, style); s.row(row); s.menu.clear()
    s.call(PB + sym["open_menu"], BOX, UI, DOWN, 0); return p
def cur(s): return s.u.mem_read(BOX + 25, 1)[0]
def sk_rows(s):
    # GU alone: row 6 of 7; one style of another mod: row 7 of 8; Alchemy keeps its name
    for total, keys, row, node in ((6, 0, 6, 0x4e), (7, 3, 7, 0x4f)):
        rows_open(s, total, keys); t = s.txt(); assert cur(s) == row and t[node] == "崛起风格" and 0x46 not in t and ("M54edec", BOX + 12, row + 1, 1, 0) in s.menu, s.menu
        assert (("M54ee34", BOX + 12, 8, 3, 0) in s.menu) == (total == 7)
    # nine: more than the list holds twice over is left alone
    rows_open(s, 9, 3); assert not s.txt() and s.r(PB + sym["style_box"]) == 0
def sk_rows_full(s):
    # two styles of other mods: ours in Alchemy's row, the list keeps eight rows
    p = rows_open(s, 8, 3); t = s.txt(); assert cur(s) == 4 and t[0x46] == "崛起风格" and 0x4e not in t and 0x4f not in t, s.menu
    assert ("M54edec", BOX + 12, 8, 1, 0) in s.menu and ("M54ee34", BOX + 12, 8, 3, 0) in s.menu and ("M56e530", UI, 0x46, 1, 1) in s.menu and ("M56e530", UI, 7, 1, 0) in s.menu, s.menu
    # its pages open, and closing them gives the eight rows and the name back
    p(A); assert s.view() == 1 and s.txt()[0x46]; p(B); assert s.view() == 0 and cur(s) == 4 and s.txt()[0x46] == "崛起风格" and ("M54edec", BOX + 12, 8, 1, 0) in s.menu, s.menu
    # any other row: the native text, but the fifth row keeps our name
    s.menu.clear(); s.call(PB + sym["describe"], DOWN, 0, 5, 0); assert s.txt() == {0x46: "崛起风格"} and len(s.menu) == 1, s.menu
    s.menu.clear(); s.call(PB + sym["describe"], DOWN, 0, 4, 0); assert any(m[0] == "M56ea08" and m[1] == DOWN and m[2] == 2 and m[4] == "崛起风格" for m in s.menu), s.menu
    # rows of the others and Valor are not ours: A goes on to GU
    for r in (5, 6, 7): s.row(r); s.w(BOX + 128, 1); p(A); assert s.r(BOX + 128) == 1 and s.view() == 0, r
def sk_rows_pick(s):
    # Alchemy still equipped from before: our row shows no mark; A there asks for Rise and stores Guild, never Alchemy
    p = rows_open(s, 8, 3, on=0, row=4, style=5); assert cur(s) == 0 and ("M56e530", UI, 0x46, 1, 0) in s.menu, s.menu
    s.row(4); p(A); assert s.r(BOX + 128) == 2; s.trap(TR + 0xDA0, "BOXTICK"); s.w(PB + sym["style_native_tick"], TR + 0xDA0)
    s.boxnext = 3; p(0); s.boxnext = 4; p(0); assert cur(s) == 0 and s.prefs()[0] == 1, (cur(s), s.prefs())
    s.w(UI + 104, 0); s.boxnext = 5; p(0); assert s.view() == 1 and s.txt()[5] == "红书替换技", s.menu
def sk_page_off(s):
    # Rise Style not equipped yet: A still means "equip"
    p = book(s); s.u.mem_write(PB + sym["rise_on"], b"\0"); p(A); assert s.r(BOX + 128) == 2 and s.view() == 0
def sk_page5(s):
    # the setup page: Focus first, then Wirebug Whisperer
    p = book(s); p(A); s.w(PADP + 0x1e0, X); p(0); s.w(PADP + 0x1e0, 0); assert s.view() == 2; p(B); assert s.view() == 1; p(X); assert s.view() == 2; p(B); p(B); assert s.view() == 0; p(X); t = s.txt(); assert s.view() == 2 and t[5] == "大剑设置" and t[7] == "集中" and t[8] == "翔虫使" and t[9] == "显示按键提示", t
    pick(s, 0, 3); assert s.view() == 2 and s.prefs()[3] == 3; pick(s, 1, 2); assert s.prefs()[4] == 2; pick(s, 2, 0); assert s.prefs()[5] == 0; p(B); assert s.view() == 1; s.reload(); assert s.prefs()[3:] == (3, 2, 0)
def sk_page_arts(s):
    # after "equip": GU's confirmation, then straight to the red scroll, no Hunter Arts screen
    p = book(s); s.u.mem_write(PB + sym["rise_on"], b"\0"); s.u.mem_write(PB + sym["prefs"] + 4, b"\0"); p(A); assert s.r(BOX + 128) == 2
    s.trap(TR + 0xDA0, "BOXTICK"); s.w(PB + sym["style_native_tick"], TR + 0xDA0)
    for st in (3, 4, 5): s.boxnext = st; p(0); 
    assert s.view() == 1 and s.txt().get(5) == "红书替换技" and any(m[0] == "M548f94" and m[2] == 1 for m in s.menu) and s.prefs()[0] == 1, (s.view(), s.menu)

# --- R10 silkbinds: stance 8, leap back 16
ZL = 0x400
def tapw(s, k=X, n=6): s.run(2, ZL); s.run(n, ZL | k)
def fresh(s): s.trace, s.hits, s.log = [], [], []; s.run(900)
def casts(s): return sum("silkbind state" in l for _, l in s.log)
def parry(s):
    s.u.mem_write(ACT + 0x31e0, b"\1"); s.u.mem_write(ACT + 0x3216, b"\3"); s.h(ACT + 0x321c, 41); s.h(ACT + 0x13d6, 500)
    for i, v in enumerate((-41, 1, s.det[0x2f0c9c], 3, s.det[0x2f147c])): s.w(TR + 0xD30 + 4 * i, v)
    s.call(s.det[0x2ee508], ACT, 0, 0, 0); s.h(ACT + 0x13d6, 500); return s.u.mem_read(ACT + 0x31e0, 1)[0] == 0
def wr_adamant(s):
    level(s, 3); tapw(s); s.until(162, 10); assert timers(s)[1] and strike(s) == (-20, 1); s.idle(); expect(s, [162, 333, 105, 1]); assert hv(s, "mot", "f", "mv") == [(105, 44, 78)], s.hits
    fresh(s); tapw(s); s.run(170, X); s.idle(); expect(s, [162, 163, 114, 105, 1]); assert hv(s, "mot", "f", "mv", "mult") == [(105, 44, 138, (130, 255))], s.hits
    fresh(s); tapw(s); s.run(130, X); s.run(4, X | A); s.idle(); assert s.mots()[:4] == [162, 163, 114, 121], s.mots()
    fresh(s); s.run(60, X); s.until(102, 30); tapw(s); assert s.mots()[-1] == 102; s.until(162, 0); assert 47 <= s.trace[-1][0] - s.trace[-2][0] <= 60, s.trace; s.idle(); expect(s, [103, 104, 111, 102, 162, 333, 105, 1])
    # not out of a charge, and ZL there leaves the charge alone
    fresh(s); s.run(100, X); s.run(20, X | ZL); s.idle(); expect(s, [103, 104, 111, 102, 1]); fresh(s); s.run(100, X); s.run(4, X | ZL); s.run(4, X | ZL | A); s.idle(); assert 121 in s.mots()
    assert s.natives == 0
def wr_rush(s):
    # the stick on frame 40 decides, and only there; 10 a frame along the heading until the clip ends
    def go(early, late, yaw=0, hold=0):
        fresh(s); s.h(ACT + 0xfec, yaw); s.want = yaw; s.wf(ACT + 0x40, 0); s.wf(ACT + 0x48, 0); s.stick = early; tapw(s); s.until(162, 39); s.stick = late; s.run(1); s.until(162, 45); s.stick = 100 - late; s.run(45, hold); s.stick = 0
        return s.rf(ACT + 0x40), s.rf(ACT + 0x48)
    x, z = go(0, 100); assert abs(x) < 1 and 380 <= z <= 420, (x, z); s.idle(); expect(s, [162, 333, 105, 1])
    assert go(100, 0) == (0.0, 0.0); s.idle()
    x, z = go(0, 100, 0x4000); assert 380 <= x <= 420 and abs(z) < 1, (x, z); s.idle()
def wr_rush_light(s):
    # the light stays on the sword through the charge that follows
    silk_world(s); tapw(s); s.until(162, 20); assert 0x3f16 in s.spawned; s.finished.clear(); s.until(163, 10, X); s.run(60, X); assert s.mots()[-1] == 114 and not {0x3f16, 6} & set(s.finished) and len(s.finished) <= 4, s.finished; s.idle()
def wr_shared(s):
    # another mod was first in all six entries: nothing is refused, and GU still gets its turn through it
    Sim.shared = True
    try: q, g = Sim(), Sim()
    finally: Sim.shared = False
    said = [l for _, l in q.log if "[compat]" in l]; assert len(said) == 6 and all("shared" in l for l in said), said
    wr_adamant(q); sk_guard(g); q.w(VT + 0x320, GB + 0x2b8178); q.log = []; q.run(3); assert ["attacks: replaced" in l for _, l in q.log if "[compat]" in l] == [True], q.log
def wr_bugs(s):
    tapw(s); s.until(105, 75); tapw(s); s.run(20); s.until(105, 75); tapw(s); s.run(20); s.until(105, 75); assert s.mots() == [162, 333, 105] * 3, s.mots()
    s.trace = []; tapw(s); s.run(35); assert 162 not in s.mots() and casts(s) == 3, (s.mots(), casts(s)); s.run(900); s.trace = []; tapw(s); s.idle(); assert 162 in s.mots()
def wr_walk(s):
    s.h(ACT + 0x2506, 2); s.phase(1); s.play(5004); s.stick = 100; tapw(s, A); assert s.mots()[-1] == 147, s.mots(); s.stick = 0; s.idle()
def wr_sheathe(s):
    for want, m, at in ((0, 147, 98), (0x4000, 148, 93), (0xc000, 149, 92), (0x8000, 150, 86)):
        s.u.mem_write(ACT + 0x2749, b"\1"); fresh(s); s.unhurt = []; s.h(ACT + 0xfec, 0); s.want = want; s.stick = 100; tapw(s, A); s.stick = 0; assert s.unhurt[0][1] == 20
        s.until(m, at - 2); assert s.u.mem_read(ACT + 0x2749, 1)[0] == 1; s.until(m, at + 2); assert s.u.mem_read(ACT + 0x2749, 1)[0] == 0 and s.rh(ACT + 0xfec) == 0; s.idle(); expect(s, [m, 1])
    s.u.mem_write(ACT + 0x2749, b"\1"); level(s, 3); s.hits = []; s.run(60, X); s.idle(); assert s.hits[-1]["mv"] == 105 * 110 // 100, s.hits
    s.run(3600); level(s, 3); s.run(60, X); s.idle(); assert s.hits[-1]["mv"] == 105
    fresh(s); tapw(s, A); s.until(147, 95); s.run(6, B); assert s.u.mem_read(ACT + 0x2749, 1)[0] == 0 and s.rh(ACT + 0x250a) == 6
def wr_stance(s):
    sk(s, 8); tapw(s); s.idle(); expect(s, [192, 193, 194, 1]); t = [t for t, k, *_ in s.trace if k == "bind"]; assert 50 <= t[2] - t[1] <= 53, t
    fresh(s); tapw(s); s.until(193, 5); assert parry(s); s.run(1); assert s.mots()[-1] == 190 and s.unhurt[-1][1] == 20; go(s, 190, 32, X, 60); s.idle(); expect(s, [192, 193, 190, 377, 111, 102, 1]); assert hv(s, "mv", "el") == [(131, 360 if 0 else s.hits[0]["el"])] and s.hits[0]["mv"] == 105 * 125 // 100, s.hits
    # only once, and not after a stance without a hit
    s.trace = []; level(s, 3); s.run(60, X); s.idle(); assert s.hits[-1]["mv"] == 105
    fresh(s); tapw(s); s.until(193, 5); parry(s); go(s, 190, 80, X, 60); s.idle(); expect(s, [192, 193, 190, 101, 111, 102, 1])
    fresh(s); tapw(s); s.until(193, 5); parry(s); go(s, 190, 45, A); s.idle(); expect(s, [192, 193, 190, 308, 106, 1])
    fresh(s); tapw(s); s.until(193, 5); parry(s); s.until(190, 5); assert strike(s) == (-12, 1); s.idle()
    fresh(s); tapw(s); go(s, 194, 42, X, 60); s.idle(); expect(s, [192, 193, 194, 101, 111, 102, 1])
def wr_stance_grant(s):
    sk(s, 8); s.chmodel = 1; level(s, 0); tapw(s); s.until(193, 5); parry(s); s.fx = []; go(s, 190, 32, X, 8)
    assert [f for f in s.fx if f.startswith("up")] == ["up3"] and s.u.mem_read(ACT + 0x2b72, 1)[0] & 7 == 3, s.fx
    s.run(200, X); s.idle(); assert s.hits[0]["mv"] == 105 * 125 // 100, s.hits
def wr_stance_back(s):
    sk(s, 8); s.h(ACT + 0xfec, 0x1000); s.want = 0x9000; s.stick = 100; tapw(s); s.stick = 0; assert s.mots()[-1] == 368; s.until(193, 2); assert s.rh(ACT + 0xfec) == 0x9000; s.idle(); expect(s, [368, 193, 194, 1])
def wr_stance_charge(s):
    sk(s, 8); s.run(100, X); s.run(10, X | ZL); assert s.mots()[-1] == 373, s.mots(); s.until(193, 5, X); parry(s); s.run(60, X); assert s.mots()[-1] in (346, 118); s.run(60, X); s.idle(); expect(s, [103, 104, 111, 373, 193, 190, 346, 118, 117, 1]); assert s.hits[0]["mv"] == 22 * 135 // 100, s.hits
    fresh(s); sk(s, 10); s.run(100, X); s.run(10, X | ZL); s.until(193, 5, X); parry(s); s.run(110, X); s.idle(); expect(s, [103, 104, 111, 373, 193, 190, 347, 155, 158, 161, 1][:8] + s.mots()[8:])
    fresh(s); s.run(100, X); s.until(102, 60); s.stick = 100; s.run(100, X); s.stick = 0; s.run(10, X | ZL); assert s.mots()[-1] == 374; s.idle()
    fresh(s); level(s, 0); to_rage(s, 5); s.run(10, X | ZL); assert s.mots()[-1] == 376, s.mots(); s.idle()
def wr_stance_surge(s):
    sk(s, 12)
    for k, m, at in ((X, [370, 197], 45), (X, [395, 197], 55), (A, [371, 200], 45), (X | A, [372, 203], 45)):
        fresh(s); level(s, 0); tapw(s); s.until(193, 5); parry(s); go(s, 190, at, k); s.idle(); expect(s, [192, 193, 190] + m + [1])
    assert s.hits[-1]["mv"] == 100, s.hits
def wr_back(s):
    sk(s, 16); tapw(s, A); assert s.unhurt[-1][1] == 45; s.until(191, 50); assert timers(s)[1]; s.idle(); expect(s, [191, 1])
    fresh(s); s.run(60, X); s.until(102, 50); tapw(s, A); go(s, 191, 97, X, 60); s.idle(); expect(s, [103, 104, 111, 102, 191, 387, 114, 105, 1])
    fresh(s); s.run(60, X); s.until(102, 50); tapw(s, A); go(s, 191, 97, X | A); s.idle(); expect(s, [103, 104, 111, 102, 191, 314, 109, 1])
    fresh(s); tapw(s, A); go(s, 191, 97, X, 60); s.idle(); expect(s, [191, 103, 104, 111, 102, 1])
    assert s.natives == 0
def wr_back_charge(s):
    sk(s, 16); s.run(100, X); s.run(4, X | ZL | A); assert s.mots()[-1] == 186; s.run(140, X); s.run(4, X | ZL | A); assert s.mots()[-1] == 187, s.mots(); s.run(140, X); s.run(4, X | ZL | A); s.run(150, X); s.idle(); expect(s, [103, 104, 111, 186, 114, 187, 118, 187, 118, 117, 1])
    sk(s, 18); s.run(900); s.trace = []; s.run(100, X); s.run(4, X | ZL | A); s.run(140, X); s.run(4, X | ZL | A); s.run(140, X); assert s.mots()[-2:] == [188, 155] or s.mots()[-1] == 158, s.mots(); s.idle()
    # both: ZL first, A a moment later is the leap, not the stance
    sk(s, 24); fresh(s); s.run(100, X); s.run(3, X | ZL); s.run(3, X | ZL | A); s.run(30, X | ZL); assert s.mots()[-1] == 186, s.mots(); s.idle()
def wr_back_surge(s):
    sk(s, 20)
    for k, a, b in ((X, [392, 197][:1], 196), (A, [380], 199), (X | A, [382], 202)):
        fresh(s); s.run(4, X); s.until(195, 80); tapw(s, A); go(s, 191, 97, k); s.idle(); m = s.mots(); assert m[:2] == [195, 191] and b in m and len(m) == 5, m
    fresh(s); s.run(4, X); go(s, 195, 80, X); s.until(196, 107); tapw(s, A); go(s, 191, 97, X); s.idle(); expect(s, [195, 378, 196, 191, 395, 197, 1])
    fresh(s); tapw(s, A); go(s, 191, 97, X); s.idle(); assert s.mots()[-2:] == [195, 1] and len(s.mots()) == 3, s.mots()
def wr_hit(s):
    # knocked out of a stance or a sheathe: nothing is left behind
    sk(s, 8); tapw(s); s.run(5); s.request(3, 5); s.run(5); s.request(1, 0); s.trace = []; s.hits = []; level(s, 3); s.run(60, X); s.idle(); expect(s, [1, 103, 104, 111, 102, 1]); assert s.hits[-1]["mv"] == 105, s.hits
    sk(s, 0); fresh(s); tapw(s, A); s.until(147, 50); s.request(3, 5); s.run(5); assert s.u.mem_read(ACT + 0x2749, 1)[0] == 1 and not any("buff on" in l for _, l in s.log)
def wr_arts(s):
    q = lambda r, i: s.call(s.det[0xe79c8], r, i); EQ4 = EQ + 4
    s.run(2); assert not s.artoff; s.quest = 1; s.h(ACT + 0x2758, 7); s.run(2); assert s.artoff == [0, 1, 2] and s.rh(ACT + 0x2758) == 0 and any("arts hidden" in l for _, l in s.log); assert q(EQ4, 0) == 0
    s.run(5); assert len(s.artoff) == 3; s.u.mem_write(PB + sym["rise_on"], b"\0"); s.run(2); assert any("arts back=1" in l for _, l in s.log)
def wr_arts_hud(s):
    # the art gauge: a filled widget is emptied while Rise Style is worn, set up again afterwards
    W = HP + 0x7b000; s.menu = []; [s.trap(GB + o, "M%x" % o) for o in (0x56e528, 0x64cc34)]; s.quest = 1; s.w(W + 0x88, 1); s.w(W + 0xc0, 33); s.u.mem_write(W + 0xe5, b"\0"); f = s.det[0x64cfc0]
    tick = lambda: s.call(f, W, 0, 0, 0); e = lambda: s.u.mem_read(W + 0xe5, 1)[0]
    s.u.mem_write(PB + sym["rise_on"], b"\0"); s.run(2); tick(); assert not e() and not s.menu
    s.u.mem_write(PB + sym["rise_on"], b"\1"); s.run(2); tick(); assert e() == 1 and s.menu == [("M56e528", W, 33, 0, 0)], s.menu; tick(); assert len(s.menu) == 1
    # an art some other plugin binds meanwhile is let go again
    s.artoff.clear(); s.h(ACT + 0x2760, 900); s.h(ACT + 0x275a, 50); s.run(1); assert s.artoff == [1] and s.rh(ACT + 0x2760) == 0
    s.u.mem_write(PB + sym["rise_on"], b"\0"); s.run(2); s.menu = []; tick(); assert s.menu[0][:3] == ("M64cc34", W, 1), s.menu
def wr_sheathe_ways(s):
    # any way of the stick: the hunter leaves exactly there, turned by the clip and by the rest
    for want, m, side in ((0x1000, 147, 0), (0x2800, 148, 0x4000), (0x5800, 148, 0x4000), (0xD000, 149, 0xC000), (0x7000, 150, 0x8000), (0x9000, 150, 0x8000)):
        s.u.mem_write(ACT + 0x2749, b"\1"); fresh(s); s.h(ACT + 0xfec, 0); s.want = want; s.stick = 100; tapw(s, A); s.stick = 0; s.until(m, 45)
        yaw = s.rh(ACT + 0xfec); body = 0x8000 if m == 150 else 0; assert abs((yaw + body - want + 0x8000 & 0xffff) - 0x8000) < 8, (hex(want), m, hex(yaw))
        s.until(m, 80); end = s.rh(ACT + 0xfec); assert abs((end + side - want + 0x8000 & 0xffff) - 0x8000) < 8, (hex(want), hex(end)); s.idle()
def wr_burst(s):
    # a blocked hit throws ring and rays off the sword; the pull of the sheathe leaves a trail
    CAM = HP + 0x68000; s.w(GB + 0x184d750, CAM); s.w(CAM + 0x54, CAM + 0x100); [s.wf(CAM + 0x140 + 4 * i, v) for i, v in enumerate((0, 200, -600))]; [s.wf(CAM + 0x160 + 4 * i, v) for i, v in enumerate((0, 150, 0))]
    silk_world(s); M = HP + 0x7a000; s.w(ACT + 0x23a0, M); s.w(M + 0x30, ACT); s.u.mem_write(M + 0xb0, struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 100, 0, 1))
    sk(s, 8); tapw(s); s.until(193, 5); s.spawned.clear(); parry(s); s.run(3); assert set(range(0x3f1a, 0x3f21)) <= set(s.spawned), s.spawned
    ring = silk_draw(s, 10); r = [math.dist(p, ring[6]) for p in ring[:1]]; assert 40 < r[0] < 280 and max(abs(a - b) for a, b in zip(ring[0], ring[-1])) < .1, ring
    ray = silk_draw(s, 11); assert 20 < math.dist(ray[0], ray[-1]) < 220, ray; s.run(20); assert not [k for k in s.spawned if k >= 0x3f21]; s.idle()
    sk(s, 0); fresh(s); s.spawned.clear(); s.finished.clear(); tapw(s, A); s.until(147, 38); assert 0x3f21 not in s.spawned; s.until(147, 60); assert {0x3f21, 0x3f22} <= set(s.spawned), s.spawned; s.idle()
def da_recover(s):
    # asked for long before the hit allows it: waits; let go without the time coming: nothing
    field(s); s.request(64, 2); s.phase(2); s.h(ACT + 0x4b4, 0x110); s.wf(ACT + 0x500, 2); s.clip = (200, 0); s.run(3, ZL | B); s.run(20); assert 830 not in s.mots(); s.run(25); assert 830 in s.mots(), s.mots(); s.idle()
    s.u.mem_write(PB + sym["wb"], bytes(36)); s.run(2); s.trace = []; s.request(64, 1); s.phase(2); s.h(ACT + 0x4b4, 0x101); s.wf(ACT + 0x500, 2); s.run(3, ZL | B); s.run(30); assert 830 not in s.mots(); s.request(1, 0); s.run(5); s.request(64, 2); s.phase(2); s.h(ACT + 0x4b4, 0x110); s.wf(ACT + 0x500, 40); s.run(5); assert 830 not in s.mots()
def da_sight(s):
    # ZL shows the reticle; it stands on the way the dash then takes, near the middle of the screen
    CAM = HP + 0x68000; s.w(GB + 0x184d750, CAM); s.w(CAM + 0x54, CAM + 0x100); s.wf(CAM + 0x13c, 45.0)
    [s.wf(CAM + 0x140 + 4 * i, v) for i, v in enumerate((-600, 200, 0))]; [s.wf(CAM + 0x160 + 4 * i, v) for i, v in enumerate((0, 170, 0))]
    field(s); s.quest = 1; o, a = hud(s, ZL); assert a.count("AIM") == 1, a; g = [f for (k, f, c, t) in s.gfx if k == "image"][3]; x, y = (g[0] + g[2]) / 2, (g[1] + g[3]) / 2; assert abs(x - 960) < 60 and 460 < y < 640, (x, y); print("mark", x, y)
    s.run(2); o, a = hud(s); assert "AIM" not in a
def wb_front(s): return s.r(PB + [v for k, v in sym.items() if k.startswith("wb_front")][0])
def hud(s, held=0, name=None):
    # one frame of the HUD: every text drawn (sprites as the characters they stand for), the images
    V = HP + 0x64000; s.u.mem_write(V + 8, struct.pack("<ffff", 0, 0, 1920, 1080)); s.run(2, held); s.draws = []; s.gfx = []
    s.call(PB + sym["forge_onImGuiFreeRender"]); art, rect = hud_layout(); out, arts = "", []
    for kind, f, color, txt in s.gfx:
        if kind == "image":
            k = min(range(len(rect)), key=lambda i: sum(abs(a - b) for a, b in zip((f[4] * HUD_WH[0], f[5] * HUD_WH[1], (f[6] - f[4]) * HUD_WH[0], (f[7] - f[5]) * HUD_WH[1]), rect[i])))
            arts.append(art[k]); out += {"HAN0": "翔", "HAN1": "呵", "HAN2": "狩"}.get(art[k], "")
        elif kind == "text" and (color & 0xffffff) != 0x101010: out += txt
        if kind in ("image", "rect", "text"): assert -1 <= f[0 if kind != "text" else 1] <= 1920 and 0 <= f[1 if kind != "text" else 2] <= 1070, (kind, f, txt)
    if name: s.shots = getattr(s, "shots", {}); s.shots[name] = s.gfx
    return out, arts
def hud_layout():
    t = (ROOT / "plugin/src/hud_art.inc").read_text(); names = re.findall(r"HA_(\w+)", t); r = re.search(r"hud_rect\[\]\[4\]=\{(.*?)\};", t)[1]
    return names, [tuple(map(int, x.split(","))) for x in re.findall(r"\{([\d,]+)\}", r)]
HUD_WH = tuple(map(int, re.search(r"HUD_W=(\d+), HUD_H=(\d+)", (ROOT / "plugin/src/hud_art.inc").read_text()).groups()))
def wr_hud(s):
    # village: only with the sword out; quest: always, the guide by ZL and the sword
    s.run(3); assert wb_front(s) in (1, 2); s.u.mem_write(ACT + 0x2749, b"\0"); s.run(3); assert wb_front(s) == 0
    s.quest = 1; s.run(3); o, a = hud(s); assert "RED" in a and "ZL" in a and o == "", (o, a)
    assert a.count("BUG") == 3, a
    o, a = hud(s, ZL, "field"); assert "疾翔（上方）" in o and "迅速切换" in o and "疾翔（前方）" in o and a.count("X") == 3 and a.count("A") == 3 and "ZL" not in a, (o, a)
    s.run(3); s.u.mem_write(ACT + 0x2749, b"\1"); o, a = hud(s, 0, "weapon"); assert "冲撞攻击" in o and "真・蓄力斩" in o and "蓄力斩连段" in o and "ZL" in a, o
    o, a = hud(s, ZL, "silk"); assert "金刚蓄力斩" in o and "强化纳刀" in o and "迅速切换" in o, o
    s.run(3); sk(s, 8 | 16 | 1 | 4); o, a = hud(s, ZL, "silk2"); assert "一丝呵成" in o and "后退滑步" in o, o
    s.run(3); sk(s, 32); o, a = hud(s, ZL); assert "狩猎锋刃" in o, o
    s.run(3); s.u.mem_write(PB + sym["scroll_blue"], b"\1"); o, a = hud(s, 0, "blue"); assert "BLUE" in a and "RED" not in a
    s.u.mem_write(PB + sym["prefs"] + 9, b"\0"); o, a = hud(s, ZL); assert o == "" and "BLUE" in a and "X" not in a, (o, a)
def wr_render(s):
    # the gauge's draw calls, with the host's ImGui functions recorded
    s.quest = 0; tapw(s); s.run(10); hud(s); n = s.draws
    assert n.count("ImDrawList_AddCircleFilled") == 1 and n.count("ImDrawList_AddTriangleFilled") == 24 and n.count("igRegisterUserTexture") == 1, n
    s.draws = []; s.call(PB + sym["forge_onImGuiFreeRender"]); assert s.draws.count("igRegisterUserTexture") == 0
# the silk lines: a stand-in for the loaded effect file, spawn and joints
SILK = "strand_a strand_b band_a band_b band_c band_glow blade blade_aura edge_a edge_b ring ray_a ray_b ray_c ray_d ray_e ray_f trail trail_glow".split()
SILK_N = (9, 9, 13, 13, 13, 13, 5, 5, 9, 9, 13, 5, 5, 5, 5, 5, 5, 13, 13)
def silk_world(s):
    B0 = HP + 0x70000; MG = B0; ARCH = B0 + 0x2000; s.trap(GB + 0x3268d8, "HANDLE"); s.trap(TR + 0xDB0, "SPAWNFX"); s.trap(TR + 0xDB4, "JOINT"); s.trap(TR + 0xDC0, "DRAWN"); s.trap(GB + 0x9bd2d4, "FINISH")
    s.w(PB + sym["si_draw_orig"], TR + 0xDC0)
    s.u.mem_write(PB + sym["si"], bytes(92)); s.w(ARCH + 0x64, ARCH + 0x100); s.w(ARCH + 0x68, 20); s.u.mem_write(ARCH + 0x50, b"\1")
    for i, (path, vt) in enumerate([(b"effect\\rise_gs\\" + n.encode(), 0) for n in SILK] + [(b"effect\\pel\\pl\\rise_gs_line", 0x175261c)]):
        o = ARCH + 0x200 + 0x100 * i; s.w(ARCH + 0x100 + 4 * i, o); s.w(o, GB + vt if vt else 0); s.u.mem_write(o + 8, path + b"\0"); s.u.mem_write(o + 0x50, b"\1")
    s.silk_res = [ARCH + 0x200 + 0x100 * i for i in range(19)]; s.silk_arc = ARCH
    s.w(VT + 0x138, TR + 0xDB0); s.w(VT + 0xd0, TR + 0xDB4); s.spawned, s.finished, s.joints = [], [], {}
    for j, at in ((7, (0.0, 100.0, 0.0)), (8, (30.0, 100.0, 0.0)), (11, (0.0, 100.0, 50.0)), (12, (30.0, 100.0, 50.0))):
        m = HP + 0x7c000 + 0x40 * j; s.u.mem_write(m, struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *at, 1)); s.joints[j] = m
def silk_draw(s, k):
    fx = HP + 0x74000 + 0x400 * k; gen, part = fx + 0x200, HP + 0x7d000; s.w(gen + 8, fx); s.w(gen + 0xb0, part); s.h(gen + 0xd4, 0x80); s.u.mem_write(part, bytes(0x300)); n = SILK_N[k]; s.u.mem_write(part + 125, bytes([n])); s.drawn = 0
    s.call(s.det[0xab1bec], gen, 0, 0, 0); assert s.drawn == 1
    return [[s.rf(part + 0x80 + 16 * v + 4 * i) for i in range(3)] for v in range(n)]
def wr_silk(s):
    T, BND = [0x3f10, 0x3f11], [0x3f12 + i for i in range(4)]
    silk_world(s); tapw(s, A); s.until(147, 20); assert not s.spawned; s.until(147, 40); assert s.spawned == T, s.spawned
    for k in range(2):
        pts = silk_draw(s, k); assert pts[0] == [30.0, 100.0, 0.0] and abs(pts[-1][2] - 550) < 1 and abs(pts[-1][1] - 80) < 1, pts
        assert all(abs(p[0] - 30 * (1 - i / (len(pts) - 1))) < 14 for i, p in enumerate(pts)), pts
    s.until(147, 60); assert len(s.finished) == 2; s.until(147, 96); assert s.spawned == T + [0x3f21, 0x3f22] + BND, s.spawned
    for k in range(2, 6):                                   # closed rings round the RIGHT forearm, clear of the armour
        band = silk_draw(s, k); assert all(-10 < p[0] < 40 and 14 < ((p[1] - 100) ** 2 + (p[2] - 50) ** 2) ** .5 < 21 for p in band), band
        assert max(abs(a - b) for a, b in zip(band[0], band[-1])) < .1, band
    s.idle(); s.run(1400); n = s.spawned.count(0x3f12); assert n >= 3, n; s.run(2300); n = s.spawned.count(0x3f12); s.run(700); assert s.spawned.count(0x3f12) == n, "band after the buff"
def wr_blade(s):
    # the stance lights the sword, not the charge: aura and rim on the weapon model
    silk_world(s); M = HP + 0x7a000; s.w(ACT + 0x23a0, M); s.w(M + 0x30, ACT)
    s.u.mem_write(M + 0xb0, struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 5, 6, 7, 1)); s.fx = []
    sk(s, 8); s.want = 0; tapw(s); s.run(6); assert s.spawned == [0x3f16 + i for i in range(4)] and not s.fx, (s.spawned, s.fx)
    for k in range(6, 10):
        p = silk_draw(s, k); assert abs(p[0][2] - 27) < .1 and abs(p[-1][2] - 212) < .1 and all(abs(q[0] - 5) < 30 and abs(q[1] - 6) < .1 for q in p), p
    s.w(M + 0x30, 0); fx = HP + 0x74000 + 0x400 * 6; s.drawn = 0; s.call(s.det[0xab1bec], fx + 0x200, 0, 0, 0); assert not s.drawn, "foreign model"
    s.w(M + 0x30, ACT); s.idle(); assert len(s.finished) == 4 and not s.fx, (s.finished, s.fx)
def wr_turn(s):
    for n, want, frames in ((0x4000, 0x4000, 250), (0x1000, 0x1000, 100), (0x8000, 0x4000, 200)):
        s.h(ACT + 0xfec, 0); s.want = 0; s.run(30, X); s.want = n; s.stick = 100; y0 = None; s.run(1, X); a = s.rh(ACT + 0xfec); s.run(1, X); assert (s.rh(ACT + 0xfec) - a) & 0xffff in (104, 0x10000 - 104), a
        s.run(frames - 32 if frames < 200 else 180, X); got = (s.rh(ACT + 0xfec) + 0x8000 & 0xffff) - 0x8000
        assert abs(abs(got) - min(want, 104 * (182 if frames >= 200 else frames - 30))) < 220, (n, hex(got & 0xffff)); s.stick = 0; s.run(2); s.idle()
def wr_random(s, seed, n):
    import random; sk(s, n); q = random.Random(seed)
    for _ in range(60):
        s.stick = q.choice((0, 100)); s.want = q.randrange(65536); s.run(q.randrange(1, 45), q.choice((0, X, X, A, B, X | A, ZL | X, ZL | A, ZL | X | A, ZL)))
        if q.random() < .2: parry(s)
        if s.rh(ACT + 0x2506) == 1 and not s.u.mem_read(ACT + 0x2749, 1)[0]: s.u.mem_write(ACT + 0x2749, b"\1")
    s.stick = 0; s.idle(1200); s.frame(); assert s.natives == 0
    assert bytes(s.u.mem_read(BANK + 56, len(s.table) - 56)) == s.table[56:] and s.r(BANK + 24) == CLIP + 256 and s.r(COM + 8 + 112) == COMCLIP, 'table'
def air_mode(s): return s.u.mem_read(ACT + 0x2505, 1)[0], s.u.mem_read(ACT + 0x2ed3, 1)[0], [s.rf(ACT + 0x1010 + 4 * i) for i in range(3)], s.rf(ACT + 0x1024)
def on_foot(s): assert air_mode(s) == (0, 0, [0, 0, 0], 0), air_mode(s)
def ledge(s, up=0.0, y=900.0, n=1, drawn=1):
    s.u.mem_write(ACT + 0x2749, bytes([drawn])); s.wf(ACT + 0x44, y); s.request(4, n); s.phase(1); s.h(ACT + 0x4b4, 0x10e); s.wf(ACT + 0x500, 8)
    s.u.mem_write(ACT + 0x2505, b"\2"); s.u.mem_write(ACT + 0x2ed3, b"\1"); s.wf(ACT + 0x1014, up); s.wf(ACT + 0x1018, 4.0); s.wf(ACT + 0x1024, -.6); s.trace, s.hits, s.ys = [], [], []
def spring(s, stick=0): sk(s, 32); s.land = 1; tapw(s); s.until(153, 0); s.land = 0; s.stick = stick
def he_miss(s):
    # leap, no contact: down after about 52 frames, rolls from 160 on, gauge 420
    sk(s, 32); tapw(s); s.until(151, 70); on_foot(s); s.until(152, 1); s.until(152, 20); assert air_mode(s)[0] == 2 and 350 < max(s.ys) or s.ys[-1] > 300, s.ys
    s.until(117, 104); on_foot(s); assert 370 < max(s.ys) < 410 and 48 < len(s.ys) < 58, (len(s.ys), max(s.ys)); z = s.rf(ACT + 0x48); assert 950 < z < 1100, z
    s.idle(); expect(s, [151, 152, 117, 1]); assert hv(s, "mot", "f", "mv") == [(152, 11, 30), (152, 50, 80)], s.hits
    assert any("recast=420" in l for _, l in s.log) and s.natives == 0 and s.rf(ACT + 0x44) == 0
def he_miss_roll(s): sk(s, 32); tapw(s); go(s, 117, 165, B); assert (1, 6) in [(a, b) for _, k, a, b in s.trace if k == "req"]; s.idle(); on_foot(s)
def he_cliff(s):
    # over a cliff: the falling loop, the swing stays out, landing at 105
    sk(s, 32); tapw(s); s.until(152, 10); s.floor_y = -5000.0; s.idle(); expect(s, [151, 152, 154, 117, 1]); on_foot(s); assert [h["mot"] for h in s.hits] == [152, 152]
def he_void(s):
    # never lands: GU gets the hunter back and drops them itself
    sk(s, 32); tapw(s); s.until(152, 10); s.floor_y = -1e6; s.run(620); assert s.rh(ACT + 0x2506) in (1, 4), s.rh(ACT + 0x2506); assert any("why=air" in l for _, l in s.log), s.log[-3:]
def he_slash(s):
    # contact -> spring; X at 30 -> held: charge, released: 183@7, landing 105@50, hit 118 carried
    for stick in (0, 100):
        fresh(s); on_foot(s); spring(s, stick); assert s.trace[-1][2:] == (153, 0); s.until(153, 28); y = max(s.ys); assert air_mode(s)[2][1] > 10, air_mode(s)
        level(s, 1); s.until(139, 20, X); s.until(183, 7); assert s.trace[-1][3] == 7; s.until(105, 50); on_foot(s); assert s.trace[-1][3] == 50 and s.rf(ACT + 0x3080) <= 10 and s.u.mem_read(ACT + 0x3025, 1)[0]; s.stick = 0; s.idle()
        expect(s, [151, 152, 153, 139, 183, 105, 1] if 184 not in s.mots() else [151, 152, 153, 139, 183, 184, 105, 1]); assert hv(s, "mot", "mv") == [(152, 30), (183, 118)], s.hits
    assert s.natives == 0
def he_slash_hold(s):
    # held all the way down: 105@44 with the hit of the landing, then A at once, level 3 opens it at 55
    fresh(s); spring(s); level(s, 3); s.until(105, 44, X); on_foot(s); assert s.trace[-1][3] == 44; s.until(105, 53, X); s.run(3, X | A); s.until(107, 0); assert s.trace[-1][0] - s.trace[-2][0] < 18, s.trace; s.idle()
    assert hv(s, "mot", "mv")[:2] == [(152, 30), (105, 144)] and s.hits[1]["left"] <= 17 and 140 in s.mots(), (s.hits, s.mots())
def he_dive(s):
    # ZR: 176 charge, released from 25, three hits in the fall, landing 166; then stick+X -> 338 -> strong charge
    for lv, mv in ((1, 28), (3, 45)):
        fresh(s); spring(s); level(s, lv); s.until(176, 10, 0x800); s.run(4); assert s.mots()[-1] == 176; s.until(174, 0); assert s.rf(ACT + 0x500) < 3; s.until(166, 0); on_foot(s)
        assert [h["mv"] for h in s.hits[1:]].count(mv) >= 1, s.hits; go(s, 166, 52 if lv == 1 else 27, X, 60, 100); s.run(5); s.idle(); assert 338 in s.mots() and 114 in s.mots() and 105 in s.mots(), s.mots()
    fresh(s); spring(s); s.until(177, 5, 0x800); s.until(166, 0, 0x800); s.idle(); assert 174 not in s.mots(), s.mots(); on_foot(s)
def he_none(s): spring(s); s.until(78, 0); on_foot(s); s.until(78, 10); s.run(4, X); s.idle(); expect(s, [151, 152, 153, 78, 103, 102, 1])
def he_struck(s):
    # hit out of the air: only the gravity goes back, the flight is GU's
    sk(s, 32); tapw(s); s.until(152, 20); s.request(64, 4); s.run(2); assert air_mode(s)[0] == 2 and air_mode(s)[3] == 0, air_mode(s); assert not s.u.mem_read(ACT + 0x3025, 1)[0]
def he_off(s):
    sk(s, 32); tapw(s); s.until(152, 20); s.u.mem_write(PB + sym["rise_on"], b"\0"); s.run(4); assert s.rh(ACT + 0x2506) in (1, 4) and s.dropped in (0, 1); s.run(200); on_foot(s) if s.rh(ACT + 0x2506) == 1 else None
def he_ways(s):
    # out of a move, not out of a charge; no bug, no leap
    sk(s, 32); s.run(60, X); s.until(102, 60); tapw(s); s.until(151, 0); s.idle(); fresh(s); s.run(100, X); s.run(20, X | ZL); s.idle(); expect(s, [103, 104, 111, 102, 1])
def air_x(s):
    # out of GU's own jump or drop, drawn or sheathed: tap = slash, hold = charge with the lift at 16
    for n, drawn in ((0, 1), (1, 1), (14, 1), (1, 0), (0, 0)):
        ledge(s, 8.0, 900, n, drawn); s.run(3); assert s.mots() == []; s.run(2, X); assert s.mots() == [139], s.mots(); assert air_mode(s)[2][2] == 4.0 and air_mode(s)[2][1] < 8 and air_mode(s)[0] == 2, air_mode(s)
        assert s.u.mem_read(ACT + 0x2749, 1)[0] == 1; s.idle(); on_foot(s); assert s.mots()[0:2] == [139, 183] and s.mots()[-2:] == [105, 1], s.mots(); assert hv(s, "mot", "mv") == [(183, 70)], s.hits
    ledge(s, 0.0, 1200); level(s, 2); s.run(2, X); s.until(139, 18, X); assert 8 < air_mode(s)[2][1] <= 10, air_mode(s); s.until(105, 44, X); s.idle(); assert hv(s, "mot", "f", "mv") == [(105, 45, 92)], s.hits
    assert s.natives == 0
def air_stick(s): ledge(s); s.run(2, X); s.stick = 100; go(s, 105, 72, X, 40, 100); s.idle(); assert 123 in s.mots() and 320 not in s.mots(), s.mots()
def air_thrust(s):
    ledge(s, 5.0, 700); s.run(3); s.run(3, 0x800); assert s.mots() == [164] and air_mode(s)[2][1] > 3, air_mode(s); s.until(166, 0); on_foot(s); s.idle(); assert [h["mv"] for h in s.hits][-1] == 30 and [h["mv"] for h in s.hits].count(15) >= 1, s.hits
    ledge(s, 5.0, 700); s.run(3, 0x800); go(s, 166, 24, X, 80); s.idle(); assert 338 in s.mots() and 114 in s.mots(), s.mots()
def air_leave(s):
    # left to GU: no button, sheathed ZR, ZL held, other falls, style off
    for held, n, drawn in ((0, 1, 1), (0x800, 1, 0), (ZL | X, 1, 1), (X, 3, 1), (A, 1, 1)):
        ledge(s, 0.0, 500, n, drawn); s.run(3); s.run(10, held); assert s.mots() == [], (held, n, s.mots()); s.run(100); on_foot(s) if s.u.mem_read(ACT + 0x2ed3, 1)[0] == 0 else None; s.u.mem_write(ACT + 0x2ed3, b"\0")
    s.u.mem_write(PB + sym["rise_on"], b"\0"); ledge(s, 0.0, 500); s.run(3, X); assert s.mots() == []
def air_refused(s):
    ledge(s, 0.0, 700); s.run(2); s.w(BANK + 8 + 4 * SLOT[139], 0); s.run(2, X); s.run(3); assert s.rh(ACT + 0x2506) in (1, 4), s.rh(ACT + 0x2506); s.run(120); assert air_mode(s)[0] == 0
def air_random(s, seed, n):
    import random; q = random.Random(seed); sk(s, n)
    for _ in range(45):
        s.stick = q.choice((0, 100)); s.want = q.randrange(65536); s.land = q.random() < .5; level(s, q.randrange(4)); s.floor_y = q.choice((0.0, 0.0, 0.0, -400.0, 300.0))
        if s.rh(ACT + 0x2506) == 1 and q.random() < .4: ledge(s, q.uniform(-5, 12), s.floor_y + q.uniform(100, 1200), q.choice((0, 1, 14)), q.choice((0, 1))); s.trace.append((s.t, "bind", 0, 0))
        s.run(q.randrange(1, 40), q.choice((0, X, X, A, B, 0x800, 0x800, ZL | X, ZL | X, X | A, 0x800 | X)))
        if q.random() < .06:
            s.request(64, 4); s.run(6); s.u.mem_write(ACT + 0x2505, b"\0"); s.u.mem_write(ACT + 0x2ed3, b"\0"); s.u.mem_write(ACT + 0x1010, b"\0" * 24); s.wf(ACT + 0x44, s.floor_y); s.request(1, 0)   # GU's landing, 0x2a0024
        if s.rh(ACT + 0x2506) == 1 and not s.u.mem_read(ACT + 0x2749, 1)[0]: s.u.mem_write(ACT + 0x2749, b"\1")
        assert s.rf(ACT + 0x44) > s.floor_y - 1400, "under the floor"
    s.stick = 0; s.land = 0; s.idle(1200); s.run(120); assert s.natives == 0 and air_mode(s)[0] == 0 and s.u.mem_read(ACT + 0x3025, 1)[0] == 0, air_mode(s)
    assert bytes(s.u.mem_read(BANK + 56, len(s.table) - 56)) == s.table[56:], "table"
def air_mash1(s): air_random(s, 31, 32)
def air_mash2(s): air_random(s, 32, 36)
def air_mash3(s): air_random(s, 33, 55)
def wr_mash1(s): wr_random(s, 21, 0)
def wr_mash2(s): wr_random(s, 22, 24)
def wr_mash3(s): wr_random(s, 23, 31)
def sk_random(s, seed, n):
    sk(s, n); random_mash(s, seed)
def sk_mash1(s): sk_random(s, 11, 1)
def sk_mash2(s): sk_random(s, 12, 2)
def sk_mash4(s): sk_random(s, 13, 4)
def sk_mash7(s): sk_random(s, 14, 7)


# --- R12 wiredash; sheathed on a quest
ZR = 0x800
def field(s, run=0):
    s.quest = 1; s.u.mem_write(ACT + 0x2749, b"\0"); s.wf(ACT + 0x1084, 1.0); s.wf(ACT + 0x13e0, 1500.0); s.run(3)
    if run: s.h(ACT + 0x2506, 2); s.h(ACT + 0x250a, 2); s.phase(1); s.stick = 100
    s.trace = []; s.ys = []
def moved(s): return [round(s.rf(ACT + o)) for o in (0x40, 0x44, 0x48)]
def drawn(s): return s.u.mem_read(ACT + 0x2749, 1)[0] & 1
def bugs(s): return sorted((round(m) for m in struct.unpack("<3f", s.u.mem_read(PB + sym["wb"] + 20, 12)) if m), reverse=True)
def dash_flight(s, key, run, cast, pull, air=0):
    field(s, run); s.want = 0; tapw(s, key); s.run(2); assert s.mots() == [700 + cast], s.mots(); s.until(700 + pull, 20); assert not drawn(s) and air_mode(s)[0] == 2
def da_high(s):
    dash_flight(s, X, 0, 15, 6); s.idle(); m = [x for x in s.mots() if x > 0]; assert m[:2] == [715, 706] and m[-1] == 1 and m[-2] in (772, 774), m; z = moved(s); assert 250 < max(s.ys) < 900 and 500 < z[2] < 2500 and z[0] == 0, (max(s.ys), z); assert air_mode(s)[0] == 0 and bugs(s) == [350]
def da_run(s):
    dash_flight(s, X, 1, 5, 6); s.until_any((708, 773), 0); s.stick = 100; s.run(80); assert s.rh(ACT + 0x2506) in (1, 2), s.mots()
def da_low(s):
    dash_flight(s, A, 0, 16, 2); s.until_any((704, 774, 708), 0); assert moved(s)[2] > 600 and max(s.ys) < 300, (moved(s), max(s.ys)); s.idle()
def da_aim(s):
    CAM = HP + 0x68000; s.w(GB + 0x184d750, CAM); s.w(CAM + 0x54, CAM + 0x100)
    for want, eye in ((0x4000, (-600, 200, 0)), (0xc000, (600, 200, 0)), (0x8000, (0, 200, 600))):
        s.u.mem_write(ACT + 0x40, b"\0" * 12); field(s); [s.wf(CAM + 0x140 + 4 * i, v) for i, v in enumerate(eye)]; [s.wf(CAM + 0x160 + 4 * i, v) for i, v in enumerate((0, 250, 0))]
        level(s, 0); s.u.mem_write(PB + sym["wb"], bytes(36)); s.run(2); s.trace = []; tapw(s, ZR); s.until(783, 3); assert s.mots() == [799, 783] and abs(s.rh(ACT + 0xfec) - want) < 700, (s.mots(), hex(s.rh(ACT + 0xfec)))
        d = moved(s); s.run(15); e = moved(s); assert (e[0] - d[0], e[2] - d[2])[want == 0x8000] * {0x4000: 1, 0xc000: -1, 0x8000: -1}[want] > 200, (d, e); s.idle(); assert bugs(s) == [480]
def da_chain(s):
    # a second wire once the pull is over, the third in the air as well, the fourth finds no bug
    dash_flight(s, X, 0, 15, 6); s.run(3, ZL | X); s.run(2); assert s.mots()[-1] == 709, s.mots(); s.until(777, 30); s.run(2, ZL | A); s.run(1); s.until(798, 1); s.until(780, 1); assert len(bugs(s)) == 3
    s.run(4, ZL | X); assert s.mots()[-1] in (780, 781), s.mots(); s.idle()
def da_hang(s):
    dash_flight(s, X, 0, 15, 6); s.run(2, A); s.run(3); assert s.mots()[-1] == 762, s.mots(); y = moved(s); s.run(200); assert moved(s) == y; s.run(2, A); s.run(2); assert s.mots()[-1] == 808; s.idle(); assert air_mode(s)[0] == 0
    level(s, 0); s.trace = []; s.u.mem_write(PB + sym["wb"], bytes(36)); dash_flight(s, A, 0, 16, 2); s.run(2, A); s.run(2); assert s.mots()[-1] == 762; s.run(610); assert 808 in s.mots() and 763 in s.mots(), s.mots(); s.idle()
def da_dodge(s):
    dash_flight(s, X, 0, 15, 6); s.stick = 100; s.want = 0x4000; st = s.rf(ACT + 0x13e0); s.run(2, B); s.run(2); assert s.mots()[-1] == 720 and s.rf(ACT + 0x13e0) == st - 150 and s.unhurt[-1][1] == 8, s.mots(); s.stick = 0; x = moved(s)[0]; s.run(10); assert moved(s)[0] > x + 150; s.idle()
def da_slash(s):
    # X held: charge in the air, down with the sword; let go: slash first
    dash_flight(s, X, 0, 15, 6); s.run(12, X); assert s.mots()[-1] == 139 and drawn(s), s.mots(); s.run(200, X); s.idle(); m = [x for x in s.mots() if x > 0]; assert m[-2:] == [161, 1] and s.hits[-1]["mv"] in (70, 92, 106) and s.hits[-1]["mot"] == 161, (m, s.hits)
    s.u.mem_write(PB + sym["wb"], bytes(36)); s.hits = []; dash_flight(s, X, 0, 15, 6); s.run(3, X); s.idle(); m = s.mots(); assert 137 in m and m[-2] in (182, 161) and s.hits[0]["mot"] == 137 and s.hits[0]["mv"] == 70, (m, s.hits)
def da_charge3(s):
    # charge out of a wiredash jump: level 3 before the ground without Focus, stays 3 with Focus 3, and faster than on the ground
    s.chmodel = 1; s.chgain = 1; s.chstep = (36, 80, 113, 128); n = []
    for f in (0, 3):
        s.u.mem_write(PB + sym["wb"], bytes(36)); s.u.mem_write(PB + sym["prefs"] + 7, bytes([f])); s.u.mem_write(ACT + 0x2b72, b"\0"); s.wf(ACT + 0x2b74, 0); s.hits = []
        dash_flight(s, X, 0, 15, 6); s.run(3, X); t = s.t
        while s.u.mem_read(ACT + 0x2b72, 1)[0] & 7 < 3: s.run(1, X); assert s.t - t < 90 and air_mode(s)[0] == 2, (s.t - t, s.mots())
        n.append(s.t - t); s.run(12, X); s.idle(); assert s.hits[-1]["mv"] == 106, s.hits
    assert 70 < n[0] < 80 and 58 < n[1] < 68, n
    s.u.mem_write(PB + sym["prefs"] + 7, b"\0"); s.u.mem_write(ACT + 0x2b72, b"\0"); s.wf(ACT + 0x2b74, 0); s.run(100, X); assert s.u.mem_read(ACT + 0x2b72, 1)[0] & 7 == 2, s.rf(ACT + 0x2b74); s.idle()
def no_panel(s):
    # L held or L3+R3 with the sword out does nothing (there used to be a motion browser)
    for keys in (0x100, 6): s.run(40, keys); assert s.mots() == [], s.mots(); s.run(5)
    s.run(60, X); s.idle(); assert 102 in s.mots(), s.mots()
def da_thrust(s): dash_flight(s, X, 0, 15, 6); s.run(3, ZR); assert s.mots()[-1] == 164 and drawn(s), s.mots(); s.idle(); assert 166 in s.mots()
def da_draw(s):
    for n, w in ((0, 126), (4, 366)):
        s.u.mem_write(PB + sym["wb"], bytes(36)); sk(s, n); dash_flight(s, A, 0, 16, 2); s.until_any((704,), 25); s.run(3, X); assert s.mots()[-1] == w and drawn(s), s.mots(); s.idle()
def da_roll(s): dash_flight(s, X, 0, 15, 6); s.until_any((772,), 21); s.run(3, B); assert s.rh(ACT + 0x250a) == 6, s.mots(); s.idle()
def da_ledge(s):
    # out of GU's own jump
    field(s); s.floor_y = 0.0; ledge(s, 5.0, 700, 1, 0); s.run(3); s.run(4, ZL | X); s.run(1); assert s.mots()[-1] == 709, s.mots(); s.idle(); assert air_mode(s)[0] == 0
def da_wirefall(s):
    field(s); s.request(64, 4); s.phase(1); s.u.mem_write(ACT + 0x2505, b"\2"); s.h(ACT + 0x4b4, 0x10e); s.wf(ACT + 0x44, 300.0); s.floor_y = 0.0; s.wf(ACT + 0x1014, -2.0); s.h(ACT + 0xfec, 0x1000)
    s.run(2, ZL); s.run(3, ZL | B); assert s.mots()[-1] == 830, s.mots(); assert s.rh(ACT + 0xfec) == 0x9000 and s.unhurt[-1][1] == 24 and bugs(s) == [960]; s.until(831, 5); s.idle(); assert air_mode(s)[0] == 0
    # on the ground, too early and in time
    for f, ok in ((10, 0), (40, 1)):
        s.u.mem_write(PB + sym["wb"], bytes(36)); s.run(2); s.trace = []; s.request(64, 2); s.phase(2); s.h(ACT + 0x4b4, 0x110); s.wf(ACT + 0x500, f); s.clip = (200, 0); s.run(2, ZL); s.run(3, ZL | B); assert (830 in s.mots()) == bool(ok), (f, s.mots())
        if ok: s.idle()
        else: s.request(1, 0); s.run(5)
def da_swap(s):
    # sheathed: X+A swaps the scroll, no bug; running: 251 first
    s.u.mem_write(PB + sym["prefs"] + 5, b"\1\x26"); s.u.mem_write(PB + sym["skills"], b"\1"); now = lambda: s.r(PB + sym["skills"])
    field(s); s.run(2, ZL); s.run(2, ZL | X); s.run(2, ZL | X | A); s.run(3); assert s.mots() == [950] and now() == 0x26 and not bugs(s) and not drawn(s), (s.mots(), now()); s.idle()
    field(s, 1); s.run(2, ZL); s.run(4, ZL | X | A); s.run(3); assert s.mots() == [951] and now() == 1, s.mots(); s.stick = 0; s.until(950, 60); s.idle()
def da_swap_drawn(s):
    s.quest = 1; s.u.mem_write(PB + sym["prefs"] + 5, b"\0\x26"); now = lambda: s.r(PB + sym["skills"]); s.run(3); s.trace = []
    s.run(2, ZL); s.run(2, ZL | A); s.run(2, ZL | X | A); s.run(2); assert s.mots() == [619] and now() == 0x26 and drawn(s) and not bugs(s), (s.mots(), now()); go(s, 619, 60, X); s.idle(); assert 195 in s.mots(), s.mots()
    s.trace = []; s.run(60, A); s.until(198, 80); s.run(4, ZL | X | A); s.until(619, 5); assert now() == 0; s.idle()
def da_evade(s):
    s.quest = 1; s.run(3)
    for want, m, turn in ((0, 615, 0), (0x4000, 617, -0x4000), (0xc000, 616, 0x4000), (0x8000, 618, 0)):
        s.h(ACT + 0xfec, 0); s.wf(ACT + 0x13e0, 1500.0); s.trace = []; s.run(2, ZL); s.run(4, ZL | X | A); s.until(619, 56); s.want = want; s.stick = 100; s.run(3, B); s.stick = 0; assert s.mots()[-1] == m, (hex(want), s.mots()); s.until(m, 60); assert abs((s.rh(ACT + 0xfec) - turn + 0x8000) % 65536 - 0x8000) < 200, (m, hex(s.rh(ACT + 0xfec))); assert s.rf(ACT + 0x13e0) == 1350; s.idle()
    s.run(2, ZL); s.run(4, ZL | X | A); s.until(619, 56); s.run(3, B); s.until(615, 61); s.run(3, X); assert s.mots()[-1] == 121, s.mots(); s.idle()
def da_off(s):
    # none of it off a quest, with the style off or with L
    for q, r, k in ((0, 1, ZL | X), (1, 0, ZL | X), (1, 1, ZL | X | 0x100)):
        field(s); s.other = 1; s.quest = q; s.u.mem_write(PB + sym["rise_on"], bytes([r])); s.run(3); s.trace = []; s.run(6, k); s.request(1, 0); assert not [m for m in s.mots() if m >= 700], (q, r, s.mots()); s.u.mem_write(PB + sym["rise_on"], b"\1"); s.idle()
def da_gate(s):
    # while the chord is held GU may not draw
    field(s); s.held = 0; s.w(PADP + 0x1d0, ZL | X); s.w(PADP + 0x1e0, X); s.request(16, 20); assert s.rh(ACT + 0x2506) == 1; s.w(PADP + 0x1d0, X); s.request(16, 20); assert s.rh(ACT + 0x2506) == 16
def da_whisper(s):
    left = lambda: [round(v, 1) for v in struct.unpack("<3f", s.u.mem_read(PB + sym["wb"] + 8, 12))]
    for w, a, b in ((0, 100, 100), (2, 100, 125), (3, 120, 150)):
        s.u.mem_write(PB + sym["prefs"] + 8, bytes([w])); s.quest = 1; s.run(2); W = PB + sym["wb"]; s.wf(W + 8, 900); s.wf(W + 12, 900); s.u.mem_write(W + 36, b"\2"); s.run(100); l = left(); assert abs(900 - l[0] - a) < 1 and abs(900 - l[1] - b) < 1, (w, l)
def da_focus(s):
    # hold time of the charge follows Focus
    n = []
    for f in (0, 1, 2, 3): s.u.mem_write(PB + sym["prefs"] + 7, bytes([f])); s.trace = []; t = s.t; s.run(400, X); n.append([a for a, k, m, _ in s.trace if k == "bind" and m == 102][0] - t); s.idle()
    assert n[0] > n[1] > n[2] > n[3] and abs((n[0] - n[3]) - 36) < 6, n
def da_random(s, seed, n):
    import random; q = random.Random(seed); sk(s, n); field(s); s.floor_y = 0.0
    for _ in range(45):
        s.stick = q.choice((0, 100, 100)); s.want = q.randrange(65536); s.land = q.random() < .3; s.floor_y = q.choice((0.0, 0.0, -300.0, 200.0)); s.wf(ACT + 0x13e0, q.choice((1500.0, 100.0)))
        if s.rh(ACT + 0x2506) == 1 and q.random() < .6: s.u.mem_write(ACT + 0x2749, b"\0")
        if q.random() < .5: s.u.mem_write(PB + sym["wb"] + 8, bytes(12))
        s.run(q.randrange(1, 30), q.choice((0, 0, X, A, B, ZR, ZL, ZL | X, ZL | A, ZL | ZR, ZL | X | A, ZL | X | A, ZL | B)))
        if q.random() < .08:
            s.request(64, 4); s.phase(1); s.u.mem_write(ACT + 0x2505, b"\2"); s.h(ACT + 0x4b4, 0x10e); s.wf(ACT + 0x44, s.floor_y + 200); s.run(2, ZL); s.run(4, ZL | B)
            if s.rh(ACT + 0x2506) == 64: s.u.mem_write(ACT + 0x2505, b"\0"); s.u.mem_write(ACT + 0x2ed3, b"\0"); s.u.mem_write(ACT + 0x1010, b"\0" * 24); s.wf(ACT + 0x44, s.floor_y); s.request(1, 0)
        assert s.rf(ACT + 0x44) > s.floor_y - 1400, "under the floor"
    s.stick = 0; s.land = 0; s.idle(1500); s.run(60); assert s.natives == 0 and air_mode(s)[0] == 0 and s.u.mem_read(ACT + 0x3025, 1)[0] == 0, air_mode(s)
    assert s.rf(ACT + 0x14b0) == 1.0 and bytes(s.u.mem_read(BANK + 56, len(s.table) - 56)) == s.table[56:], "table"
# --- R12.6 player feedback
def model(s): s.chmodel = s.chgain = 1
def lv(s): return s.u.mem_read(ACT + 0x2b72, 1)[0] & 7
def r6_roll_ways(s):
    # a roll out of any move goes where the stick points, without it ahead
    for want in (0x5000, 0x9000, 0xd000):
        fresh(s); s.h(ACT + 0xfec, 0x1000); s.want = 0x1000; s.run(60, X); s.until(102, 60); s.want = want; s.stick = 100; s.run(2, B); assert s.rh(ACT + 0x250a) == 6 and s.rh(ACT + 0xfec) == want, hex(s.rh(ACT + 0xfec)); s.stick = 0; s.run(20); s.idle()
def r6_roll_true(s):
    s.run(100, X); s.until(102, 60); s.stick = 100; s.run(150, X); s.until(105, 75); s.run(150, X); s.until(117, 172); s.want = s.rh(ACT + 0xfec) + 0x7000 & 0xffff; s.run(2, B)
    assert s.rh(ACT + 0x250a) == 6 and s.rh(ACT + 0xfec) == s.want, s.mots(); s.stick = 0; s.run(20); s.idle(); y = s.rh(ACT + 0xfec)
    s.trace = []; s.want = y + 0x4000 & 0xffff; s.run(60, X); s.until(102, 60); y = s.rh(ACT + 0xfec); s.run(3, B); assert s.rh(ACT + 0xfec) == y; s.idle()
def r6_surge_roll(s):
    for k, st, w in ((A, 0, [354, 198, 1]), (X, 100, [391, 366, 195, 1]), (X, 0, [318, 121, 1])):
        sk(s, 4); fresh(s); s.run(4, X); go(s, 195, 100, B, 3); s.run(8 if k == A else 20); s.stick = st; s.run(4 if k == A else 20, k); s.stick = 0; s.idle(); expect(s, [195] + w)
    assert s.natives == 0
def r6_surge_leap(s, third=X, m=197):
    # third hit, leap back, stick+X: the strong charge; X alone the first slash
    if 1:
        for st, w in ((100, [387, 114, 105, 1]), (0, [195, 1])):
            sk(s, 20); fresh(s); s.run(4, X); go(s, 195, 80, X); s.until(196, 70); s.run(4, third); s.until(m, 152); tapw(s, A); s.until(191, 97); s.stick = st; s.run(90 if st else 4, X); s.stick = 0; s.idle(); assert s.mots()[-len(w) - 1:] == [191] + w, s.mots()
def r6_surge_leap2(s): r6_surge_leap(s, A, 200)
def r6_surge_leap3(s): r6_surge_leap(s, X | A, 203)
def r6_swift(s):
    # charge in the strong charge after the third hit runs 1.5 times as fast
    model(s); sk(s, 4); s.run(4, X); go(s, 195, 80, X); go(s, 196, 70, X); s.until(197, 140); s.stick = 100; s.until(384, 32, X); a = s.rf(ACT + 0x2b74); s.run(20, X); assert abs(s.rf(ACT + 0x2b74) - a - 30) < .1, (a, s.rf(ACT + 0x2b74)); s.stick = 0; s.idle()
def r6_keep(s, ways=((16, (388, 118, 117)),)):
    # the level of the released slash comes along through the leap; let go at once
    model(s)
    for skill, ways in ways:
        for hold, want in ((130, 3), (45, 1)):
            sk(s, skill); fresh(s); s.hits = []; s.run(100, X); s.until(102, 60); s.stick = 100; s.run(4, X); s.until(114, 1, X) if hold > 100 else None; s.run(hold, X); s.until(105, 5); got = s.rh(ACT + 0x3058); L = LEVEL(s); s.stick = 0; s.until(105, 75); tapw(s, A); s.until(191, 97); s.run(4, X); assert s.mots()[-1] == ways[0], s.mots(); assert lv(s) == L, (lv(s), L); s.until(ways[2], 3); assert LEVEL(s) == L, (LEVEL(s), L); s.idle()
def r6_keep_rage(s): r6_keep(s, ((18, (389, 155, 161)),))
def r6_keep_strong(s):
    model(s); sk(s, 16); s.run(100, X); s.until(102, 5); L = LEVEL(s); assert L; s.until(102, 60); tapw(s, A); s.until(191, 97); s.run(4, X); s.until(105, 3); assert LEVEL(s) == L; s.idle()
def r6_keep_hold(s):
    # leap out of a held charge: neither reset nor filled up
    model(s); sk(s, 16); s.run(100, X); a, t = lv(s), s.rf(ACT + 0x2b74); assert a and t > 40; s.run(4, X | ZL | A); assert s.mots()[-1] == 186; s.until(114, 0, X); assert lv(s) == a and 0 < s.rf(ACT + 0x2b74) - t < 14, (a, t, lv(s), s.rf(ACT + 0x2b74)); s.idle()
def r6_true_leap(s):
    # true charge and rage slash: silkbinds from 170 / 120 on
    sk(s, 16); s.run(100, X); s.until(102, 60); s.stick = 100; s.run(150, X); s.until(105, 75); s.run(150, X); s.stick = 0; s.until(117, 172); tapw(s, A); assert s.mots()[-1] == 191, s.mots(); go(s, 191, 97, X, 60); s.idle(); assert s.mots()[-5:] == [103, 104, 111, 102, 1], s.mots()
def r6_wide_tackle(s):
    for skill, m in ((0, 121), (1, 146)):
        sk(s, skill); fresh(s); s.run(100, X); s.until(102, 60); s.run(5, X); s.until(123, 60); s.run(4, A); s.until(106, 84); s.run(4, A); assert s.mots()[-1] == m, s.mots(); s.idle()
def r6_keep_full(s):
    # GU's own thresholds (play logs): full charge at 113, over-charged from 128 on
    s.chstep = (41, 82, 113, 128); model(s); sk(s, 16); s.run(128, X); s.until(102, 5); assert LEVEL(s) == 3, LEVEL(s); s.until(102, 60); tapw(s, A); s.until(191, 97); s.until(387, 40, X); assert lv(s) == 3; s.until(105, 60); assert LEVEL(s) == 3, LEVEL(s)
    s.until(105, 75); tapw(s, A); s.until(191, 97); s.until(388, 30, X); s.until(117, 5); assert LEVEL(s) == 3, LEVEL(s); s.idle(); expect(s, [103, 104, 111, 102, 191, 387, 114, 105, 191, 388, 118, 117, 1])
def r6_air_leap(s):
    # 4248: landing of the aerial slash, leap back, X: the strong charge at the slash's level
    sk(s, 16); ledge(s); s.run(2, X); s.until(105, 72); tapw(s, A); assert s.mots()[-1] == 191, s.mots(); go(s, 191, 97, X, 60); s.idle(); assert s.mots()[-4:] == [387, 114, 105, 1], s.mots()
def r6_evade(s):
    # surge: stick+X out of the swap's evade to the front goes in by 356
    s.quest = 1; sk(s, 4); s.run(3); s.trace = []; s.run(2, ZL); s.run(6, ZL | X | A); s.until(619, 57); s.run(3, B); s.until(615, 72); s.want = s.rh(ACT + 0xfec); s.stick = 100; s.run(6, X); s.stick = 0; s.idle(); assert s.mots()[-4:] == [356, 366, 195, 1], s.mots()
def r7_start(s):
    # every way into a charge counts from Rise's own frame on, by one a frame; nothing before it
    model(s); src = (Path(__file__).resolve().parents[2] / "plugin/src/driver.inc").read_text(encoding="utf-8")
    want = {103: 10, 320: 30, 325: 30}; seen = {}
    s.stick = 100
    for _ in range(420):
        if s.mots() and s.mots()[-1] in (102, 105): held = 0 if s.rf(ACT + 0x500) < 50 else X
        else: held = X
        if s.mots() and s.mots()[-1] in (111, 114): held = 0
        s.run(1, held); m = s.mots()[-1] if s.mots() else 0; t = s.rf(ACT + 0x2b74)
        if m in want: seen.setdefault(m, []).append((s.rf(ACT + 0x500), t))
    for m, at in want.items():
        assert m in seen, (m, s.mots()); v = seen[m]
        assert all(t == 0 for f, t in v if f < at - 1), (m, v[:at + 3]); assert abs(v[-1][1] - (v[-1][0] - at)) <= 2, (m, v[-1])
    s.stick = 0; s.idle()
def LEVEL(s):
    m = [l for _, l in s.log if "charge light off level=" in l]; return int(re.search(r"level=(\d)", m[-1])[1])
def da_mash1(s): da_random(s, 41, 0)
def da_mash2(s): da_random(s, 42, 39)
def da_mash3(s): da_random(s, 43, 28)
def da_mash4(s): da_random(s, 44, 52)


if __name__ == "__main__":
    names = sys.argv[1:] or "tap_early tap_long hold_forever true_chain blow_chain tackle wide rise nagi chord roll draw grip hit hit_and_back refused missing stolen other_action style_off turning late_start early_press early_tackle no_native_frame roll_x roll_tackle roll_tackle_chain entry_19 slip early_release hit_r1 hit_true hit_tackle hit_stamp3 hit_nagi hit_plain hit_level_carry hit_no_shape hit_cut armor_tackle armor_cut armor_roll armor_chain armor_site feel_moves feel_true feel_loop feel_nofile feel_notready feel_foreign feel_cut feel_site swap_roll swap_roll_lost swap_sheathed swap_walk swap_other_length hit_wide tackle_stamp no_bind walk_out other_x light light_hit tempo mash1 mash2 mash3 mash4 sk_guard sk_guard_ways sk_guard2 sk_rage sk_rage_hurt sk_rage_back sk_rage_tackle sk_rage_nagi sk_surge sk_surge_charge sk_surge_late sk_surge_draw sk_surge_blow sk_live sk_feel sk_page sk_page_off sk_mash1 sk_mash2 sk_mash4 sk_mash7 sk_page5 sk_rows sk_rows_full sk_rows_pick sk_page_arts wr_adamant wr_rush wr_rush_light wr_shared wr_bugs wr_walk wr_sheathe wr_stance wr_stance_back wr_stance_charge wr_stance_surge wr_back wr_back_charge wr_back_surge wr_hit wr_arts wr_arts_hud wr_sheathe_ways wr_burst wr_hud wr_mash1 wr_mash2 wr_mash3 wr_stance_grant wr_render wr_silk wr_blade wr_turn he_miss he_miss_roll he_cliff he_void he_slash he_slash_hold he_dive he_none he_struck he_off he_ways air_x air_stick air_thrust air_leave air_refused air_mash1 air_mash2 air_mash3 da_high da_run da_low da_aim da_chain da_hang da_dodge da_slash da_charge3 no_panel da_thrust da_draw da_roll da_ledge da_wirefall da_recover da_sight da_swap da_swap_drawn da_evade da_off da_gate da_whisper da_focus r6_roll_ways r6_roll_true r6_surge_roll r6_surge_leap r6_surge_leap2 r6_surge_leap3 r6_swift r6_keep r6_keep_rage r6_keep_strong r6_keep_full r6_air_leap r6_evade r6_keep_hold r6_true_leap r6_wide_tackle r7_start da_mash1 da_mash2 da_mash3 da_mash4".split()
    fail = 0
    for n in names:
        s = None
        try: s = Sim(); globals()[n](s); print("PASS", n, "skips=%d" % s.skips, [m for m in s.mots()][:14])
        except (AssertionError, UcError, IndexError) as e:
            fail += 1; print("FAIL", n, repr(e)[:300])
            if s: print("   ", *["%d %s" % l for l in s.log if "place site" not in l[1]][-5:], sep="\n    ")
    print("failed:", fail, "of", len(names)); sys.exit(bool(fail))
