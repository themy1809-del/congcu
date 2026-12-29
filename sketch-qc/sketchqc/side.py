# -*- coding: utf-8 -*-
"""Hình chiếu đứng thứ hai (nhìn CẠNH) lấy từ một tờ GA khác, dùng để đo cao độ nozzle/bình xả.
Chỉ nhận khi vị trí section trên hình cạnh được xác định DUY NHẤT: 2 landing bar cách nhau đúng H, bình/nozzle 0°/180° đúng bề rộng nằm giữa, và mọi đĩa/nozzle 90°/270° rơi đúng cao độ đã đo trên GA chính (±3 mm)."""
import math
from . import core

def find(model, docs):
    pots = [a for r in model.rings for a in r.apps if a["pipe"] and a["axis"] in ("+y", "-y")]
    discs = [e for e in getattr(model, "app_elev", []) if e["pipe"]]
    lb = 2 * max([r.r.get("lb_out", 0) for r in model.rings] + [0])
    if not pots or not discs or not lb: return None
    H = model.H; pot = max(pots, key=lambda a: a["reach"]); found = []
    for d in docs or []:
        for vid, ins in core.group_views(d).items():
            t = core.view_title(d, ins); S = t[2]
            if not S or S < 100 or len(ins) < 300: continue
            g = core.walk_view(d, ins, kinds=("Part",)); V = {}
            for q in g.segs:
                if abs(q[1] - q[3]) * S < 0.5: a = V.setdefault(round(q[1], 3), [1e9, -1e9]); a[0] = min(a[0], q[2], q[4]); a[1] = max(a[1], q[2], q[4])
            L = {x: (a + b) / 2 for x, (a, b) in V.items() if abs((b - a) * S - lb) <= 8}
            if len(L) < 2: continue
            B = {k: [q / S for q in b] for k, b in core.part_boxes(g, S, (0, 0)).items()}
            for x0, yc in L.items():
                for s in (1, -1):
                    x1 = x0 + s * H / S
                    if not any(abs(x - x1) * S <= 2 for x in L): continue
                    lo, hi = min(x0, x1), max(x0, x1)
                    pb = [b for b in B.values() if abs((b[2] - b[0]) * S - pot["body_w"]) <= 3 and lo < (b[0] + b[2]) / 2 < hi and max(abs(b[1] - yc), abs(b[3] - yc)) * S > model.OD_top / 2 + 300]
                    if not pb: continue
                    ok = all(any(abs((b[2] - b[0]) - (b[3] - b[1])) * S <= 8 and abs((b[2] - b[0]) * S - e["body_w"]) <= 16 and abs(((b[0] + b[2]) / 2 - x0) * s * S - e["height"]) <= 3 for b in B.values()) for e in discs)
                    if ok:
                        p = pb[0]; found.append({"doc": d, "vid": vid, "ins": ins, "title": t, "S": S, "x0": x0, "s": s, "yc": yc, "geo": g, "box": B, "pot": pot, "pot_h": ((p[0] + p[2]) / 2 - x0) * s * S, "down": -1 if (p[1] + p[3]) / 2 < yc else 1})
    keys = {(id(f["doc"]), f["vid"], round(f["x0"] * f["S"] / 5), f["s"]) for f in found}
    return found[0] if len(keys) == 1 else None

def draw(sk, sv, model, ox, y0, nm_next, rows):
    """vẽ hình cạnh (trục ống thẳng đứng, đáy ở dưới) quanh x = ox; trả khoảng chiếm (trái, phải)"""
    S, s, x0, yc, H, R = sv["S"], sv["s"], sv["x0"], sv["yc"], model.H, model.OD_top / 2
    T = lambda x, y: (ox - s * (y - yc) * S, y0 + s * (x - x0) * S)
    keep = {k for k, b in sv["box"].items() if min((b[0] - x0) * s, (b[2] - x0) * s) * S >= -2 and max((b[0] - x0) * s, (b[2] - x0) * s) * S <= H + 22 and (b[3] - b[1]) * S < 9000}
    for q in sv["geo"].segs:
        if q[6] in keep: sk.line(T(q[1], q[2]), T(q[3], q[4]))
    for a in sv["geo"].arcs:
        if a[7] not in keep and not (0 <= (a[1] - x0) * s * S <= H and a[3] * S < 2000): continue
        a0, a1 = (0, 360) if a[6] else (a[4], a[5]); a1 += 360 if a1 <= a0 else 0; n = max(6, int((a1 - a0) / 20))
        P = [T(a[1] + a[3] * math.cos(math.radians(a0 + (a1 - a0) * k / n)), a[2] + a[3] * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
        for k in range(n): sk.line(P[k], P[k + 1])
    pot = sv["pot"]; sg = 1 if -s * sv["down"] > 0 else -1       # phía bình xả trên hình
    ang = pot["angle"]; opp = (ang + 180) % 360
    sk.text((ox + sg * R * 0.8, y0 + H + 300), f"{ang}°", 125); sk.text((ox - sg * R * 0.8, y0 + H + 300), f"{opp}°", 125)
    n = nm_next(); xd = ox + sg * (pot["reach"] + 700)
    sk.dim_lin((ox + sg * R, y0), (ox + sg * pot["reach"], y0 + sv["pot_h"]), (xd, y0), 90, n); sk.label((xd + sg * 330, y0 + sv["pot_h"] / 2 - 300), n)
    sk.line((ox + sg * R * 0.9, y0 + sv["pot_h"]), (ox + sg * (pot["reach"] + 300), y0 + sv["pot_h"]), color=8)
    rows.append([n, f"Cao tim bình/nozzle Ø{pot['body_w']:.0f} hướng {ang}° từ đáy landing bar (hình cạnh)", round(sv["pot_h"], 1)])
    off = {}
    for r in model.rings:
        for a in r.apps:
            if a["axis"] in ("+x", "-x"): off[round(a["reach"])] = a["offset"]
    el = sorted(model.app_elev, key=lambda e: e["height"]); right = 0
    for k, e in enumerate(el):
        n = nm_next(); o = next((v for q, v in off.items() if abs(q - e["reach"]) <= 2), 0.0)   # offset dương = phía 0°
        px = ox + (sg if ang == 0 else -sg) * o; xd = ox - sg * (R + 900 + 600 * k); right = R + 900 + 600 * k
        sk.dim_lin((px, y0), (px, y0 + e["height"]), (xd, y0), 90, n); sk.label((xd - sg * 190, y0 + e["height"] / 2), n)
        rows.append([n, f"Cao tim từ đáy landing bar ({'nozzle/đĩa Ø%.0f' % e['body_w'] if e['pipe'] else 'gối nhỏ'}, {e['angle']}°, tim → mút {e['reach']:.0f})", round(e["height"], 1)])
    sk.text((ox, y0 - 900), f"HÌNH CHIẾU ĐỨNG B (nhìn cạnh, mặt cắt {sv['title'][1]} trên GA) – ĐO CAO ĐỘ", 200, 1)
    a, b = pot["reach"] + 1500, right + 900
    return (a, b) if sg < 0 else (b, a)
