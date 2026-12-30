"""R2: convert Rise/Sunbreak Great Sword body motions into MHGU w00.lmt.

Reads the Rise Great Sword main motion list (230 clips) and the packed GU
w00.arc, writes all clips into the empty native slots plus the extended
slots 256..331 assigned by notes/motion-manifest.csv, and repacks w00.arc.

Bone map / quaternion packing follow the proven HBG/CB conversion in
refs/MHGU-Rise-Style-Hammer (build_animation_bank.py, build_runtime_bank.py,
rise_charge_blade/build_motions.py), re-implemented here for great sword.
"""
import csv
import hashlib
import json
import math
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/r1"))
sys.path.insert(0, str(ROOT / "refs/MHGU-Rise-Style-Hammer/06_tools"))
from rise_motion import MotionList, qmul, qnorm, qrotate  # noqa: E402
import gu_lmt  # noqa: E402
import arc_pack  # noqa: E402

RISE_MOT = Path(r"G:\natives\STM\player\mot\plw_GreatSword_100.motlist.528")
GU_W00_ARC = Path(r"H:\Windows-MHGUXX-Relink\data\romfs\nativeNX\arc\player\quest\w00.arc")
OUT_ROMFS = ROOT / "build/R2/romfs"
MEMBER = r"player\mot\w00\w00"
MANIFEST = ROOT / "notes/motion-manifest.csv"
REPORT = ROOT / "build/R2/motion_report.json"

BONE_MAP = {
    0: "Waist_00", 1: "Spine_00", 2: "Spine_01", 3: "Neck_00", 4: "Head_00",
    5: "L_Arm_00", 6: "L_Arm_01", 7: "L_Arm_02", 8: "L_Arm_03",
    9: "R_Arm_00", 10: "R_Arm_01", 11: "R_Arm_02", 12: "R_Arm_03",
    14: "L_Leg_00", 15: "L_Leg_01", 16: "L_Leg_02",
    17: "R_Leg_00", 18: "R_Leg_01", 19: "R_Leg_02",
}
ANIM_HEAD = 0x40
TRACK = 0x24


def sample_source(curves, bones, name, kind, frame):
    curve = curves.get((name, kind))
    if curve is not None:
        return curve.sample(frame)
    return bones[name]["quat" if kind == 1 else "pos"]


def root_yaw_angles(motions, mid, frames):
    curve = motions.curves(mid, {"Root"}, kinds=(1,))["Root", 1]
    angles = []
    for frame in range(frames + 1):
        q = qnorm(curve.sample(frame))
        x, _, z = qrotate(q, (0.0, 0.0, 1.0))
        angle = math.atan2(x, z)
        if angles:
            while angle - angles[-1] > math.pi:
                angle -= 2 * math.pi
            while angle - angles[-1] < -math.pi:
                angle += 2 * math.pi
        angles.append(angle)
    return angles


def convert(motions, bones, mid):
    meta = motions.motions[mid]
    src_frames = meta["frames"]
    frames = int(math.ceil(src_frames))
    times = [min(float(i), float(src_frames)) for i in range(frames + 1)]
    names = set(BONE_MAP.values()) | {"Root", "Cog"}
    curves = motions.curves(mid, names, kinds=(0, 1))
    rootpos, pelvispos, pelvisquat, others = [], [], [], {b: [] for b in BONE_MAP if b != 0}
    for frame in times:
        qr = sample_source(curves, bones, "Root", 1, frame)
        qc = sample_source(curves, bones, "Cog", 1, frame)
        pc = sample_source(curves, bones, "Cog", 0, frame)
        pw = sample_source(curves, bones, "Waist_00", 0, frame)
        point = qrotate(qr, tuple(a + b for a, b in zip(pc, qrotate(qc, pw))))
        rootpos.append((*[100.0 * v for v in sample_source(curves, bones, "Root", 0, frame)], 1.0))
        pelvispos.append((*[100.0 * v for v in point], 1.0))
        pelvisquat.append(qnorm(qmul(qmul(qr, qc), sample_source(curves, bones, "Waist_00", 1, frame))))
        for bone, name in BONE_MAP.items():
            if bone == 0:
                continue
            others[bone].append(qnorm(sample_source(curves, bones, name, 1, frame)))
    tracks = [dict(bone=255, usage=4, values=rootpos),
              dict(bone=0, usage=0, values=pelvisquat),
              dict(bone=0, usage=1, values=pelvispos)]
    for bone, name in BONE_MAP.items():
        if bone != 0:
            tracks.append(dict(bone=bone, usage=0, values=others[bone]))
    # Root heading: split yaw into a GU root-rotation track, remove it from the hips.
    angles = root_yaw_angles(motions, mid, frames)
    yaw_delta = angles[-1] - angles[0]
    if max(abs(a - angles[0]) for a in angles) > 1e-3:
        rotations = [(0.0, math.sin(a * 0.5), 0.0, math.cos(a * 0.5)) for a in angles]
        inverses = [(0.0, -r[1], 0.0, r[3]) for r in rotations]
        pelvisquat[:] = [qnorm(qmul(q, p)) for q, p in zip(inverses, pelvisquat)]
        pelvispos[:] = [(*qrotate(q, p[:3]), 1.0) for q, p in zip(inverses, pelvispos)]
        tracks.insert(0, dict(bone=255, usage=3, values=rotations))
    # GU root displacement is relative to the clip start.
    x0, y0, z0, _ = rootpos[0]
    rootpos[:] = [(x - x0, y - y0, z - z0, 1.0) for x, y, z, _ in rootpos]
    return dict(
        source_motion_id=mid, name=meta["name"], frames=frames + 1, loop="_Loop" in meta["name"],
        source_frames=src_frames, yaw_delta_deg=math.degrees(yaw_delta),
        root_dx=rootpos[-1][0] / 100.0, root_dz=rootpos[-1][2] / 100.0,
        root_dy_min=min(v[1] for v in rootpos) / 100.0, root_dy_max=max(v[1] for v in rootpos) / 100.0,
        tracks=tracks)


def pack_quat(q, delta):
    mask = 16383
    vals = []
    for v in q:
        scaled = min(mask // 2, int(abs(v) * 4096 + 0.5))
        vals.append((-scaled if v < 0 else scaled) & mask)
    word = (vals[0] << 42) | (vals[1] << 28) | (vals[2] << 14) | vals[3]
    return struct.pack("<Q", (delta << 56) | word)


def expand_motion_table(original, capacity):
    headers = gu_lmt.anims(original)
    table_end = 8 + 4 * len(headers)
    shift = (4 * (capacity - len(headers)) + 15) & ~15
    expanded = bytearray(original[:table_end] + bytes(shift) + original[table_end:])
    pointer_fields = set()
    for slot, header in enumerate(headers):
        if not header:
            continue
        gu_lmt.blocks(original, header)
        pointer_fields.update((8 + slot * 4, header, header + 0x34))
        tracks, count = struct.unpack_from("<II", original, header)
        for i in range(count):
            track = tracks + i * TRACK
            pointer_fields.update((track + 0x0C, track + 0x20))
        events = struct.unpack_from("<I", original, header + 0x34)[0]
        if events:
            pointer_fields.update(events + group * gu_lmt.GROUP + 0x44 for group in range(gu_lmt.GROUPS))
    for field in pointer_fields:
        pointer = struct.unpack_from("<I", original, field)[0]
        if pointer:
            if not table_end <= pointer < len(original):
                raise ValueError("native motion pointer outside payload")
            offset = field if field < table_end else field + shift
            struct.pack_into("<I", expanded, offset, pointer + shift)
    struct.pack_into("<H", expanded, 6, capacity)
    return bytes(expanded)


def encode_clips(original, clips):
    """Encode clips as a standalone LMT (indices 0..len-1) using GU's own track codecs."""
    old = gu_lmt.anims(original)
    template_off = next(o for o in old if o)
    out = bytearray(struct.pack("<4sHH", b"LMT\0", 67, len(clips)) + bytes(4 * len(clips)))

    def put(data):
        out.extend(bytes(-len(out) % 16))
        pos = len(out)
        out.extend(data)
        return pos

    for index, clip in enumerate(clips):
        clip["index"] = index
        head = bytearray(original[template_off:template_off + ANIM_HEAD])
        off = put(head)
        table = put(bytes(TRACK * len(clip["tracks"])))
        struct.pack_into("<II", out, off, table, len(clip["tracks"]))
        struct.pack_into("<I", out, 8 + 4 * index, off)
        for k, track in enumerate(clip["tracks"]):
            usage, bone = track["usage"], track["bone"]
            values = track["values"]
            rotation = usage in (0, 3)
            assert len(values) == clip["frames"]
            lower = bone in (0, 1) or 14 <= bone <= 19
            constant = all(math.dist(values[0], v) < 1e-6 for v in values)
            static = constant and (not lower if usage != 4 else True)
            typ = (2 if rotation else 1) if static else (6 if rotation else 3)
            if static:
                data = b""
            elif rotation:
                data = b"".join(pack_quat(v, int(j + 1 < len(values))) for j, v in enumerate(values))
            else:
                data = b"".join(struct.pack("<3fI", *v[:3], int(j + 1 < len(values)))
                                for j, v in enumerate(values))
            ptr = put(data) if data else 0
            struct.pack_into("<4BfII4fI", out, table + TRACK * k, typ, usage, 0, bone, 1.0,
                             len(data), ptr, *values[0], 0)
        root = next(t for t in clip["tracks"] if t["usage"] == 4)
        struct.pack_into("<II4f", out, off + 8, clip["frames"],
                         0 if clip["loop"] else 0xFFFFFFFF, *root["values"][-1][:3], 0.0)
        rot = next((t for t in clip["tracks"] if t["usage"] == 3), None)
        if rot:
            struct.pack_into("<4f", out, off + 0x20, *rot["values"][-1])
        struct.pack_into("<I", out, off + 0x34, 0)
    return bytes(out)


def verify(result, original, stock_offsets, plan):
    offsets = gu_lmt.anims(result)
    targets = {clip["slot"] for clip in plan}
    for i, before in enumerate(stock_offsets):
        if before:
            assert gu_lmt._view(original, before) == gu_lmt._view(result, offsets[i]), ("native changed", i)
        elif i < 256 and i not in targets:
            assert offsets[i] == 0, ("unexpected slot written", i)
    for clip in plan:
        off = offsets[clip["slot"]]
        assert off, clip["slot"]
        gu_lmt.blocks(result, off)
        table, count, frames, loop = struct.unpack_from("<IIII", result, off)
        assert frames == clip["frames"] and count == len(clip["tracks"]), clip["slot"]
        assert (loop == 0) == clip["loop"], clip["slot"]


def main():
    motions = MotionList(RISE_MOT.read_bytes())
    bones = {b["name"]: b for b in motions.bones}
    rows = list(csv.DictReader(open(MANIFEST, encoding="utf-8-sig")))
    plan, problems = [], []
    for row in rows:
        mid = int(row["mot_id"])
        if mid not in motions.motions:
            problems.append(("missing in motlist", mid))
            continue
        try:
            clip = convert(motions, bones, mid)
        except Exception as exc:  # noqa: BLE001 - collect all failures, never write partial
            problems.append((mid, type(exc).__name__, str(exc)))
            continue
        clip["slot"] = int(row["gu_slot"])
        clip["category"] = row["category"]
        plan.append(clip)
    if problems:
        for p in problems:
            print("FAIL", p)
        raise SystemExit(f"{len(problems)} motions failed to convert")
    slots = [c["slot"] for c in plan]
    assert len(set(slots)) == len(slots), "duplicate target slot"
    version, entries = arc_pack.parse(GU_W00_ARC)
    assert version == 17
    entry, = [e for e in entries if e["name"] == MEMBER]
    original = zlib.decompress(entry["blob"])
    assert len(original) == entry["dsize"], "archive entry size mismatch"
    stock = gu_lmt.anims(original)
    for slot in slots:
        assert slot < 256 or slot >= 256
        if slot < 256:
            assert not stock[slot], ("slot occupied", slot)
        assert slot not in (0, 8, 10), ("alias slot reserved", slot)
    capacity = max(slots) + 1
    expanded = expand_motion_table(original, capacity)
    batch = encode_clips(original, plan)
    pairs = [(i, clip["slot"]) for i, clip in enumerate(plan)]
    result = gu_lmt.splice(expanded, batch, pairs)
    verify(result, original, stock, plan)
    # Round-trip read of every inserted clip's first track as an extra sanity check.
    for clip in plan:
        off = gu_lmt.anims(result)[clip["slot"]]
        table, count = struct.unpack_from("<II", result, off)
        for k in range(count):
            t = table + TRACK * k
            size, ptr, bnd = struct.unpack_from("<III", result, t + 8)
            if ptr:
                assert ptr + size <= len(result)
    entry["blob"] = zlib.compress(result, 9)
    entry["dsize"] = len(result)
    out_arc = OUT_ROMFS / "nativeNX/arc/player/quest/w00.arc"
    out_arc.parent.mkdir(parents=True, exist_ok=True)
    arc_pack.write(out_arc, version, entries)
    # Verify the written archive member decompresses to the same bank.
    _, check = arc_pack.parse(out_arc)
    member = next(e for e in check if e["name"] == MEMBER)
    assert zlib.decompress(member["blob"]) == result
    report = {
        "source": str(RISE_MOT), "source_sha256": hashlib.sha256(RISE_MOT.read_bytes()).hexdigest(),
        "gu_arc_in": str(GU_W00_ARC), "gu_arc_out": str(out_arc),
        "w00_bank_bytes": len(result), "w00_arc_bytes": out_arc.stat().st_size,
        "native_slots_used": sum(1 for o in stock if o), "directory_count": len(gu_lmt.anims(result)),
        "clips": [{k: v for k, v in c.items() if k not in ("tracks",)} for c in plan],
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf8")
    native = sum(1 for c in plan if c["slot"] < 256)
    ext = sum(1 for c in plan if c["slot"] >= 256)
    yawed = [c["source_motion_id"] for c in plan if abs(c["yaw_delta_deg"]) > 0.5]
    dy = max(max(abs(c["root_dy_min"]), abs(c["root_dy_max"])) for c in plan)
    print(f"OK clips={len(plan)} native={native} extended={ext} capacity={capacity} "
          f"bank={len(result)}B arc={out_arc.stat().st_size}B yaw={yawed} max|root_dy|={dy:.3f}m")


if __name__ == "__main__":
    main()
