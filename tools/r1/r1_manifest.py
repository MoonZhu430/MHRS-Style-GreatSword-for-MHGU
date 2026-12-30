"""R1: build notes/motion-manifest.csv + slot assignment from parsed Rise data."""
from pathlib import Path
import csv
import json
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import gu_lmt  # noqa: E402

DATA = HERE / "data"
NOTES = ROOT / "notes"

# ---------------------------------------------------------------- FSM refs
refs = {}
for line in (NOTES / "_tmp_gs_fsm_motion_map.txt").read_text(encoding="utf8").splitlines():
    m = re.match(r"\s*(\d+)\s+(.*?)\s+::\s+\[(.*)\]\s*$", line)
    if not m:
        continue
    nid, name, body = m.groups()
    for mid in re.findall(r"mot=(\d+)", body):
        refs.setdefault(int(mid), []).append((int(nid), name.strip()))

main = json.loads((DATA / "plw_main.json").read_text(encoding="utf8"))
motions = {int(k): v for k, v in main["motions"].items()}

# ------------------------------------------------------- classification
# Hand-assigned categories for ids whose FSM node names are too generic.
MANUAL = {
    1: ("持刀待机", "持刀待机循环 atk_wait/atk_wait_main"),
    2: ("拔刀", "wp_on 拔刀动作"),
    3: ("收刀状态", "wp_off 收刀待机"),
    9: ("收刀状态", "wp_off_move 收刀移动"),
    30: ("收刀状态", "wp_off_escape 收刀回避"),
    10: ("回避", "esc_front 93f 前回避"),
    11: ("回避", "esc_left 76f 左回避"),
    12: ("回避", "esc_right 76f 右回避"),
    13: ("回避", "esc_back 93f 后回避"),
    18: ("收刀移动", "start_right_90 转向"),
    19: ("收刀移动", "start_right_180 转向"),
    20: ("收刀移动", "start_left_90 转向"),
    21: ("收刀移动", "start_left_180 转向"),
    22: ("收刀移动", "atk_run_start_main 起跑"),
    23: ("收刀移动", "main_loop 奔跑循环"),
    24: ("收刀移动", "atk_run_end_main/stop 停步"),
    71: ("收刀移动", "main 冲刺/前跑片段"),
    72: ("收刀移动", "main/main_end 冲刺收尾"),
    73: ("收刀移动", "new state C1BF1867 衔接"),
    74: ("空中/下落", "CA_FallAtkStart/start 下落"),
    75: ("空中/下落", "escape_jump_atk 空中回避攻击"),
    76: ("空中/下落", "escape_jump_atk_loop 空中回避循环"),
    77: ("落地", "land_small 小落地"),
    78: ("落地", "land_big 大落地"),
    79: ("落地", "land_big_run 大落地带惯性"),
    101: ("蓄力", "ブロッキングから溜め 衔接 55f"),
    102: ("蓄力", "tame 蓄力过渡 164f"),
    103: ("蓄力", "溜め start 46f"),
    104: ("蓄力", "溜め 21f"),
    105: ("蓄力释放", "リリース/end 190f（纵斩释放系）"),
    106: ("蓄力释放", "start 192f（强蓄力段）"),
    107: ("蓄力释放", "main 224f（真蓄力段）"),
    109: ("蓄力释放", "main 296f（真蓄力释放）"),
    111: ("未引用", ""), 112: ("未引用", ""), 113: ("未引用", ""), 114: ("未引用", ""),
    115: ("受击/倒地", "Fall 下落"),
    116: ("受击/倒地", "Land 落地"),
    117: ("蓄力释放", "end/main/強/普通 365f（蓄力斩）"),
    118: ("未引用", ""), 119: ("未引用", ""), 120: ("未引用", ""),
    121: ("蓄力释放", "main 156f（强蓄力释放系）"),
    122: ("蓄力释放", "main 210f（真蓄力释放系）"),
    123: ("蓄力衔接", "main 122f"),
    125: ("蓄力衔接", "main 80f"),
    126: ("蓄力释放", "start 40f"),
    127: ("未引用", ""), 128: ("未引用", ""), 129: ("未引用", ""), 130: ("未引用", ""),
    131: ("未引用", ""), 132: ("未引用", ""), 133: ("未引用", ""), 134: ("未引用", ""),
    135: ("未引用", ""),
    136: ("蓄力", "start 30f"),
    137: ("铁丝技-狩猎之刃", "start_wire（狩猎之刃起跳）"),
    138: ("铁丝技-狩猎之刃", "loop_wire（空中循环）"),
    139: ("空中", "空中抜刀 66f"),
    140: ("空中", "W空中溜めループ 循环"),
    146: ("地面斩击", "main 200f"),
    147: ("铁丝技-狩猎之刃", "atk_147 前冲 156f"),
    148: ("铁丝技-狩猎之刃", "atk_148 左冲 156f"),
    149: ("铁丝技-狩猎之刃", "atk_149 右冲 156f"),
    150: ("铁丝技-狩猎之刃", "atk_150 后退 156f"),
    151: ("空中", "start 74f（跳跃起跳）"),
    152: ("空中", "jump 89f"),
    153: ("空中", "ニュートラル/レバー入り 155f"),
    154: ("空中", "jump2 循环 52f"),
    155: ("流斩连段", "震度溜めループ 69f"),
    158: ("流斩连段", "溜め3just 60f"),
    161: ("铁丝技-狩猎之刃", "end（着地後HIT）_wire 312f"),
    162: ("流斩连段", "レバーあり/なし 80f"),
    163: ("流斩连段", "end 49f"),
    164: ("空中", "start/start_wire 49f"),
    165: ("空中", "loop2 循环"),
    166: ("空中", "リリース2/end 147f"),
    174: ("空中", "手動リリース2 29f"),
    175: ("空中", "loop2 循环"),
    176: ("空中", "空中抜刀2 65f"),
    177: ("空中", "W空中溜めループ2 循环"),
    178: ("铁丝技-疾翔", "hunter_wire_front_land_run_front"),
    179: ("铁丝技-疾翔", "hunter_wire_front_land_run_left"),
    180: ("铁丝技-疾翔", "hunter_wire_front_land_run_right"),
    182: ("空中", "end_wire 175f"),
    183: ("空中/下落", "start/手動リリース 60f"),
    184: ("空中/下落", "loop 循环"),
    186: ("铁丝技-收刀术", "wire_back_from_kyou_tame"),
    187: ("铁丝技-收刀术", "wire_back_from_tokon_tame"),
    188: ("铁丝技-收刀术", "wire_back_from_sindo_tame"),
    190: ("一丝呵成架势", "blocking_success 成功反击"),
    191: ("铁丝技-收刀术", "wire_back_default 112f"),
    192: ("一丝呵成架势", "blocking_start 49f"),
    193: ("一丝呵成架势", "blocking_loop 循环"),
    194: ("一丝呵成架势", "blocking_end 75f"),
    195: ("地面斩击", "縦斬り1 196f"),
    196: ("地面斩击", "縦斬りⅡ/縦斬り1後半 139f"),
    197: ("地面斩击", "main 211f"),
    198: ("地面斩击", "start 198f"),
    199: ("地面斩击", "main 170f"),
    200: ("地面斩击", "main 213f"),
    201: ("地面斩击", "main 177f（前冲5m）"),
    202: ("地面斩击", "main 194f"),
    203: ("地面斩击", "main 231f"),
    300: ("蓄力", "溜め - コピー(1) 48f"),
    301: ("蓄力释放", "リリース 24f"),
    302: ("蓄力衔接", "main 18f"),
    303: ("蓄力衔接", "to_front 42f"),
    304: ("蓄力衔接", "to_front 22f"),
    305: ("未引用", ""), 306: ("未引用", ""),
    307: ("蓄力衔接", "to_side 16f"),
    308: ("蓄力衔接", "to_side 16f"),
    309: ("蓄力衔接", "to_side 34f"),
    310: ("蓄力衔接", "to_side 32f"),
    311: ("蓄力衔接", "to_side_after 42f"),
    312: ("未引用", ""),
    313: ("蓄力衔接", "to_back 52f"),
    314: ("蓄力衔接", "to_back 30f"),
    315: ("未引用", ""), 316: ("未引用", ""),
    317: ("肩撞/防御", "to_打撃 22f"),
    318: ("肩撞/防御", "to_タックル 18f（冲撞攻击）"),
    319: ("蓄力衔接", "to_side_after 111f"),
    320: ("蓄力衔接", "main/to_強溜め 60f"),
    321: ("蓄力衔接", "to_強溜め 54f"),
    322: ("蓄力衔接", "to_kyoutame 89f"),
    323: ("蓄力衔接", "to_強溜め 60f"),
    324: ("未引用", ""),
    325: ("替换技-激昂斩", "to_tokon/闘魂へ 117f"),
    326: ("替换技-激昂斩", "to_tokon - コピー(1) 61f"),
    327: ("替换技-防御冲撞", "to_ガードタックル 41f"),
    328: ("替换技-防御冲撞", "to_ガードタックル 58f"),
    329: ("流斩连段", "叩き付け薙ぎ払いへ 64f"),
    330: ("流斩连段", "打撃へ 30f"),
    331: ("替换技-防御冲撞", "キック→ガードタックル 48f"),
    332: ("替换技-激昂斩", "to_sindo 122f"),
    333: ("蓄力释放", "end（タメ無し）33f"),
    334: ("蓄力衔接", "強溜めへ 46f"),
    335: ("替换技-激昂斩", "闘魂へ 51f"),
    336: ("流斩连段", "震度へ 54f"),
    337: ("流斩连段", "震度へ - コピー(1) 46f"),
    338: ("蓄力衔接", "強溜めつなぎ 99f"),
    339: ("流斩连段", "震度後ろ方向つなぎ 41f（转身180）"),
    340: ("替换技-防御冲撞", "回避へ 23f"),
    341: ("替换技-激昂斩", "to_打撃 37f"),
    342: ("蓄力衔接", "to_ 34f"),
    343: ("替换技-激昂斩", "to_tokon 92f"),
    344: ("替换技-激昂斩", "to_sindo - コピー(1) 97f"),
    346: ("一丝呵成架势", "to_tokon_from_blocking 42f"),
    347: ("流斩连段", "ブロッキングから震度溜め 63f"),
    348: ("地面斩击", "縦斬りⅠ⇒なぎ払いⅡ 33f"),
    349: ("地面斩击", "main - コピー(1) 42f"),
    350: ("地面斩击", "main - コピー 51f"),
    351: ("地面斩击", "main - コピー(4) 61f"),
    353: ("蓄力衔接", "to_強溜め 20f"),
    354: ("蓄力衔接", "to_強溜め 26f"),
    355: ("地面斩击", "新斬り上げつなぎ 36f"),
    356: ("蓄力衔接", "to_強溜め 45f"),
    357: ("蓄力衔接", "to_side 31f"),
    360: ("地面斩击", "切り上げⅠ→縦斬りⅡ 54f"),
    362: ("地面斩击", "切り上げⅡ⇒縦斬りⅢ 78f"),
    363: ("地面斩击", "main - コピー 39f"),
    366: ("地面斩击", "縦斬り1_回避から/縦斬り1後半 99f"),
    368: ("一丝呵成架势", "blocking_start_reverse 49f"),
    370: ("地面斩击", "切り上げⅡ⇒縦斬りⅢ前半 34f"),
    371: ("地面斩击", "main - コピー 42f"),
    372: ("地面斩击", "main - コピー 35f"),
    373: ("一丝呵成架势", "blocking_start_from_tame 49f"),
    374: ("一丝呵成架势", "blocking_start_from_kyo_tame 42f"),
    375: ("一丝呵成架势", "blocking_start_from_tokon 42f"),
    376: ("一丝呵成架势", "blocking_start_from_sindo 42f"),
    377: ("一丝呵成架势", "ブロッキング成功から溜めジャスト 44f"),
    378: ("地面斩击", "縦斬りⅠ⇒縦斬りⅡ 44f"),
    379: ("地面斩击", "main - コピー 50f"),
    380: ("地面斩击", "main - コピー 46f"),
    381: ("地面斩击", "main - コピー 57f"),
    382: ("地面斩击", "main - コピー 37f"),
    383: ("地面斩击", "切り上げⅡ⇒切り上げⅢ 42f"),
    384: ("蓄力衔接", "to_強溜め_縦斬り3 62f"),
    385: ("蓄力衔接", "to_強溜め_薙ぎ払い3 97f"),
    386: ("蓄力衔接", "to_強溜め_斬り上げ3 68f"),
    387: ("蓄力衔接", "to_強溜め_ワイヤー後方 57f"),
    388: ("一丝呵成架势", "to_tokon_from_blocking_後半 53f"),
    389: ("流斩连段", "ブロッキングから震度溜め _後半 72f"),
    391: ("地面斩击", "縦斬り1_回避から 44f"),
    392: ("地面斩击", "縦斬りⅠ⇒縦斬りⅡ 51f"),
    393: ("地面斩击", "縦斬りⅠ⇒なぎ払いⅡ 30f"),
    394: ("地面斩击", "main - コピー 34f"),
    395: ("地面斩击", "切り上げⅡ⇒縦斬りⅢ前半 30f"),
    396: ("地面斩击", "main - コピー 30f"),
    397: ("地面斩击", "main - コピー 30f"),
    400: ("收刀移动", "small_f_wp 小步前"),
    401: ("收刀移动", "small_r_wp 小步右"),
    402: ("收刀移动", "small_l_wp 小步左"),
    403: ("收刀移动", "small_b_wp 小步后"),
    404: ("收刀移动", "main 112f"),
    411: ("持刀待机", "bubble_wait_main 待机循环"),
    412: ("收刀移动", "atk_run_start_main_bubble"),
    414: ("收刀移动", "atk_run_end_main_bubble"),
    420: ("肩撞/防御", "guard_hit_s 20f"),
    421: ("肩撞/防御", "guard_hit_m 58f"),
    422: ("肩撞/防御", "guard_hit_l 104f"),
    430: ("肩撞/防御", "guard start 22f"),
    431: ("肩撞/防御", "guard main 150f 循环"),
    432: ("肩撞/防御", "guard_end 32f"),
    450: ("受击/倒地", "standup_wpon 66f"),
    451: ("受击/倒地", "standup_wpon 66f"),
    452: ("受击/倒地", "standup_wpon 91f"),
    453: ("受击/倒地", "standup_wpon 91f"),
    454: ("受击/倒地", "damage_wind_end_wpon 80f"),
    455: ("受击/倒地", "damage_ear_end_wpon 84f"),
    456: ("受击/倒地", "damage_quake_end_wpon 85f"),
    457: ("未引用", "与 1 完全相同（待机循环副本）"),
    459: ("回避", "escape_s_* 短回避 13f"),
    460: ("回避", "escape_m_* 中回避 30f"),
    461: ("回避", "escape_l_* 长回避 36f"),
    462: ("回避", "escape_*_end 57f（后方）"),
    463: ("回避", "escape_*_end 57f"),
    605: ("其它", "stone_start 58f"),
    606: ("其它", "stone_main 循环 50f"),
    607: ("其它", "stone_end 150f"),
    611: ("未引用", "1 帧空白循环"),
    615: ("回避/位移", "esc_front 156f 前冲6.9m（位移类，用途待核对）"),
    616: ("回避/位移", "esc_right 153f 右冲（位移类，用途待核对）"),
    617: ("回避/位移", "esc_left 153f 左冲（位移类，用途待核对）"),
    618: ("回避/位移", "esc_back 156f 后冲（位移类，用途待核对）"),
    619: ("铁丝技-受身", "ustusemi_A_batto/B_batto 97f（翔虫受身）"),
}


def classify(mid):
    if mid in MANUAL:
        return MANUAL[mid]
    names = "; ".join(sorted({n for _, n in refs.get(mid, [])}))
    return ("未分类", names[:80])


def priority(mid, cat):
    if cat == "未引用":
        return 4
    if cat.startswith("替换技") or cat.startswith("铁丝技") or cat in ("一丝呵成架势", "流斩连段"):
        return 2
    if cat in ("受击/倒地", "回避", "回避/位移", "落地", "空中/下落", "收纳/移动", "其它"):
        return 3
    return 1


def main_out():
    fields = ["mot_id", "name", "frames", "fps", "loop", "root_dx", "root_dz", "root_span",
              "root_yaw_delta", "fsm_ref_count", "fsm_nodes", "category", "priority",
              "gu_slot", "notes"]

    # GU free slots in w00.lmt (extracted from base quest w00.arc)
    lmt = (ROOT / "build/r1_src/w00_quest/player/mot/w00/w00").read_bytes()
    anims = gu_lmt.anims(lmt)
    reserved = {0, 8, 10}  # native action indices used for extended-slot aliasing
    free = [i for i, o in enumerate(anims) if not o and i not in reserved]

    rows = []
    for mid in sorted(motions):
        m = motions[mid]
        cat, note = classify(mid)
        rows.append(dict(mot_id=mid, name=m["name"], frames=m["frames"], fps=m["fps"],
                         loop="Y" if m["loop"] else "",
                         root_dx=m.get("root_dx", 0), root_dz=m.get("root_dz", 0),
                         root_span=m.get("root_span", 0),
                         root_yaw_delta=m.get("yaw_delta", 0),
                         fsm_ref_count=len(refs.get(mid, [])),
                         fsm_nodes="; ".join(sorted({n for _, n in refs.get(mid, [])})),
                         category=cat, priority=priority(mid, cat), gu_slot="", notes=note))

    # assign slots: priority order then mot id; native free slots first, overflow 256+
    order = sorted(rows, key=lambda r: (r["priority"], r["mot_id"]))
    next_ext = 256
    for i, r in enumerate(order):
        if i < len(free):
            r["gu_slot"] = free[i]
        else:
            r["gu_slot"] = next_ext
            next_ext += 1

    rows.sort(key=lambda r: r["mot_id"])
    with (NOTES / "motion-manifest.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    cats = {}
    for r in rows:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    ext = sum(1 for r in rows if r["gu_slot"] >= 256)
    print("rows", len(rows), "native assigned", len(rows) - ext, "extended", ext)
    for k, v in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main_out()
