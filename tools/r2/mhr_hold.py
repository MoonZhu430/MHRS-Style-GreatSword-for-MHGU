"""Minimal reader for the WeaponHold property of MOTLIST 528 / MOT 495 motions.

Only the CLIP 43 node/property tables needed to read the `WeaponHold` node's
`_leftWp` / `_rightWp` tracks are implemented (layout cross-checked with
REasy 8c35b7c file_handlers/motion/mot_clip/parser_v43.py).
"""
import struct


def _u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def _u16(d, o):
    return struct.unpack_from("<H", d, o)[0]


def _f32(d, o):
    return struct.unpack_from("<f", d, o)[0]


def _utf16z(d, o):
    end = o
    while d[end:end + 2] != b"\0\0":
        end += 2
    return d[o:end].decode("utf-16le")


def _asciiz(d, o):
    end = d.index(b"\0", o)
    return d[o:end].decode("ascii", "replace")


def _decode_value(kind, payload):
    raw = struct.pack("<Q", payload)
    if kind == 1:  # BOOL
        return bool(raw[0])
    if kind == 2:
        return struct.unpack("<b", raw[:1])[0]
    if kind == 3:
        return raw[0]
    if kind == 4:
        return struct.unpack("<h", raw[:2])[0]
    if kind == 5:
        return struct.unpack("<H", raw[:2])[0]
    if kind == 6:
        return struct.unpack("<i", raw[:4])[0]
    if kind == 7:
        return struct.unpack("<I", raw[:4])[0]
    if kind == 8:
        return struct.unpack("<q", raw)[0]
    if kind == 9:
        return payload
    if kind == 0xA:
        return struct.unpack("<f", raw[:4])[0]
    if kind == 0xB:
        return struct.unpack("<d", raw)[0]
    raise ValueError(f"unsupported property type {kind:#x}")


def motion_base_offsets(data):
    """Yield (motion_id, base_offset) for every MOT payload in the container."""
    assert _u32(data, 0) == 528 and data[4:8] == b"mlst"
    ptrs = _u64(data, 16)
    rows = _u64(data, 24)
    count = _u32(data, 48)
    for i in range(count):
        addr = _u64(data, ptrs + 8 * i)
        if not addr:
            continue
        mid = _u16(data, rows + 72 * i + 8)
        if data[addr + 4:addr + 8] != b"mot ":
            continue  # motion tree slot
        yield mid, addr


def hold_tracks(data, base):
    """Return {'left': [(frame, value)...], 'right': [...]} or {} if absent."""
    ptrs = [ _u64(data, base + 16 + 8 * i) for i in range(10) ]
    if not ptrs[4]:
        return {}
    seq_table = base + ptrs[4]
    seq_count = data[base + 116]
    found = {}
    for si in range(seq_count):
        wrapper = base + _u64(data, seq_table + 8 * si)
        clip_rel = _u64(data, wrapper + 8)
        if not clip_rel:
            continue
        clip = base + clip_rel
        if _u32(data, clip) != 0x424C4333 and _u32(data, clip + 4) != 43:
            # magic is "CLIP"? verify version only
            if _u32(data, clip + 4) != 43:
                continue
        n, p, k = _u32(data, clip + 12), _u32(data, clip + 16), _u32(data, clip + 20)
        sec = [ _u64(data, clip + 24 + 8 * i) for i in range(11) ]
        abs_sec = [ base + v if v else 0 for v in sec ]
        nodes_off, props_off, keys_off = abs_sec[0], abs_sec[1], abs_sec[2]
        ascii_off, wide_off = abs_sec[7], abs_sec[8]
        last_off = abs_sec[6]
        hold_props = []
        for ni in range(n):
            r = nodes_off + 40 * ni
            prop_count = _u16(data, r + 2)
            prop_index = _u64(data, r + 32)
            name_idx = _u64(data, r + 16)
            try:
                name = _utf16z(data, wide_off + name_idx * 2)
            except Exception:
                continue
            if not name.rsplit(".", 1)[-1].endswith("WeaponHold"):
                continue
            for pi in range(prop_count):
                pr = props_off + 72 * (prop_index + pi)
                name_index = _u64(data, pr + 16)
                pname = _asciiz(data, ascii_off + name_index)
                if pname not in ("_leftWp", "_rightWp"):
                    continue
                kind = data[pr + 45]
                member_index = _u64(data, pr + 32)
                member_count = _u16(data, pr + 40)
                flags = data[47]
                keys = []
                for ki in range(member_count):
                    kr = keys_off + 32 * (member_index + ki)
                    frame = _f32(data, kr)
                    payload = _u64(data, kr + 16)
                    keys.append((frame, _decode_value(kind, payload)))
                if flags & 4:
                    kr = last_off + 32 * _u64(data, pr + 48)
                    keys.append((_f32(data, kr), _decode_value(kind, _u64(data, kr + 16))))
                keys.sort()
                hold_props.append((pname, keys))
        for pname, keys in hold_props:
            if pname == "_leftWp":
                found["left"] = keys
            elif pname == "_rightWp":
                found["right"] = keys
    return found


if __name__ == "__main__":
    import sys, json
    path = sys.argv[1] if len(sys.argv) > 1 else r"G:\natives\STM\player\mot\plw_GreatSword_100.motlist.528"
    data = open(path, "rb").read()
    out = {}
    missing = []
    for mid, base in motion_base_offsets(data):
        tr = hold_tracks(data, base)
        if not tr:
            missing.append(mid)
            continue
        out[mid] = tr
    print("motions", len(out), "missing", missing[:10], len(missing))
    for mid in sorted(out)[:12]:
        print(mid, out[mid])
    json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else "build/r2/hold_tracks.json", "w"))
