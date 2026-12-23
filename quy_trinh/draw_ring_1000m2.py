"""Phòng 40000 x 25000 (1000 m²), ống chính MẠCH VÒNG DN100, đầu phun cách 3000 mm.

    python tools/draw_ring_1000m2.py [anh.bmp]

Mái dốc 2 phía, đỉnh mái ở giữa phòng (y = 12500, dọc cạnh 40 m). Ống nhánh chạy theo
chiều dốc, không vượt qua đỉnh mái. Cỡ ống theo số đầu phun phía sau: 1-2 đầu DN25, 3 đầu DN32.
Luôn vẽ vào bản vẽ mới và lưu Sprinkler_Test_NN.dwg. BẢN VẼ THỬ NGHIỆM.
"""
import math
import sys
from collections import Counter
from types import SimpleNamespace

import draw_sprinkler_test as base
import room_100m2 as room
from acad_com import capture, connect, new_metric_doc, pt, pts2d, retry, save_as, zoom_all
from geom import hit, on_run

W, H, WALL, STEP = 40000, 25000, 200, 3000
XS = [500 + STEP * i for i in range(14)]
YS = [500 + STEP * i for i in range(9)]
RIDGE = H // 2                                          # đỉnh mái
RX0, RX1, RY0, RY1 = 250, W - 250, RIDGE - 7500, RIDGE + 7500   # mạch vòng, đối xứng qua đỉnh
RING = [(RX0, RY0), (RX1, RY0), (RX1, RY1), (RX0, RY1)]
SUPPLY = [(-4000, RIDGE), (RX0, RIDGE)]
# (cao độ y trên mạch vòng, các hàng đầu phun từ gần đến xa)
BRANCHES = [(RY0, YS[1::-1]), (RY0, YS[2:5]), (RY1, YS[6:4:-1]), (RY1, YS[7:])]
SIZE = {1: "DN25", 2: "DN25", 3: "DN32"}                # số đầu phun phía sau -> cỡ ống
PIPE = {"DN25": ("FP-DN25", 30, 50), "DN32": ("FP-DN32", 6, 80)}
R = base.HEAD_R

# Mặt cắt 1-1: cắt ngang phòng tại x = CUT, nhìn về phía x nhỏ -> trục ngang của mặt cắt chính là y
SLOPE = 0.15
EAVE = 6000                                             # GIẢ ĐỊNH: cao độ chân mái (mép trong tường)
PIPE_GAP, HEAD_GAP = 350, 200                           # GIẢ ĐỊNH: trục ống / tấm hướng dòng dưới mái
OVERHANG, ROOF_T = 600, 100
CUT = XS[8] + 1500
SX, SY = 7500, -21000                                   # gốc mặt cắt trên bản vẽ
SEC_TOP = -5500                                         # dưới cao độ này là vùng mặt cắt
SEC_BLOCK = "SPRINKLER_SEC"
K = math.hypot(1, SLOPE)                                # chiều dài thực / chiều dài mặt bằng
DEG = math.degrees(math.atan(SLOPE))


def roof_z(y):
    return EAVE + SLOPE * min(y, H - y)


def pipe_z(y):
    return roof_z(y) - PIPE_GAP


def sec(y, z):
    return SX + y, SY + z


def setup(doc):
    base.setup(doc)
    for layer, color, _ in PIPE.values():
        doc.Layers.Add(layer).color = color
    doc.Layers.Item("FP-BRANCH").Delete()               # thay bằng layer theo đường kính
    doc.Linetypes.Load("CENTER", "acadiso.lin")
    doc.SetVariable("LTSCALE", 40.0)
    roof = doc.Layers.Add("A-ROOF")
    roof.color, roof.Linetype = 9, "CENTER"
    doc.Layers.Add("A-SECT").color = 7
    room.setup(doc)
    blk = doc.Blocks.Add(pt(0, 0), SEC_BLOCK)           # đầu phun hướng lên, gốc tại trục ống
    d = PIPE_GAP - HEAD_GAP
    blk.AddLine(pt(0, 0), pt(0, d))
    blk.AddLine(pt(-90, d), pt(90, d))
    blk.AddLine(pt(-90, d), pt(0, 40))
    blk.AddLine(pt(90, d), pt(0, 40))
    doc.SetVariable("DIMSCALE", 200.0)                  # phòng lớn: chữ kích thước 500
    ds = doc.DimStyles.Add("DIM_TEST_200")
    ds.CopyFrom(doc)
    doc.ActiveDimStyle = ds


def draw(doc):
    ms = doc.ModelSpace

    def poly(layer, pts, closed=False, width=0):
        e = retry(lambda: ms.AddLightWeightPolyline(pts2d(pts)))
        e.Layer, e.Closed = layer, closed
        if width:
            e.ConstantWidth = width
        return e

    def rect(x0, y0, x1, y1):
        poly("A-WALL", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)

    def text(s, x, y, h, center=True, rot=0):
        e = retry(lambda: ms.AddText(s, pt(x, y), h))
        e.Layer, e.StyleName = "FP-TEXT", base.STYLE
        e.Alignment = 10 if center else 9
        e.TextAlignmentPoint = pt(x, y)
        e.Rotation = math.radians(rot)

    def head(x, y, scale=1):
        retry(lambda: ms.InsertBlock(pt(x, y), base.BLOCK, scale, scale, scale, 0)).Layer = "FP-SPRINKLER"

    def dim(p1, p2, loc, rot=0, text_at=None):
        e = retry(lambda: ms.AddDimRotated(pt(*p1), pt(*p2), pt(*loc), math.radians(rot)))
        e.Layer, e.StyleName = "FP-DIM", "DIM_TEST_200"
        if text_at:                                     # ô hẹp: đưa số ra ngoài
            e.TextMovement = 2                          # acDimTextMoveNoLeader
            e.TextPosition = pt(*text_at)

    def arrow(x0, y0, x1, y1):                          # mũi tên chỉ hướng dốc xuống
        n = math.dist((x0, y0), (x1, y1))
        k = 1 - 450 / n
        e = poly("A-ROOF", [(x0, y0), (x0 + (x1 - x0) * k, y0 + (y1 - y0) * k), (x1, y1)])
        e.Linetype = "Continuous"
        e.SetWidth(1, 220, 0)

    rect(0, 0, W, H)
    rect(-WALL, -WALL, W + WALL, H + WALL)

    total = Counter()
    total["RING"] = poly("FP-MAIN", RING, True, 120).Length
    total["SUPPLY"] = poly("FP-MAIN", SUPPLY, width=120).Length
    for x in XS:
        side = 230 if x == XS[0] else -230              # cột sát mạch vòng bên trái: chữ sang phải
        for y_ring, rows in BRANCHES:
            y0 = y_ring
            for k, y in enumerate(rows):
                dn = SIZE[len(rows) - k]
                layer, _, w = PIPE[dn]
                total[dn] += poly(layer, [(x, y0), (x, y)], width=w).Length
                text(dn, x + side, (y0 + y) / 2, 200, rot=90)
                y0 = y
    n = 0
    for y in reversed(YS):
        for x in XS:
            n += 1
            head(x, y)
            text(f"SP-{n:03d}", x + (-620 if x == XS[-1] or (x == room.X0 + room.US[-1] and y < room.B) else 620),
                 y + 250, 200)                          # cột sát vách phòng 100 m²: chữ sang trái

    poly("A-ROOF", [(-WALL, RIDGE), (W + WALL, RIDGE)])
    for i in (1, 5, 8, 11):
        text("ĐỈNH MÁI", XS[i] + 1750, RIDGE + 250, 200)
    for i in (3, 10):
        for s in (-1, 1):
            arrow(XS[i] + 1350, RIDGE + s * 700, XS[i] + 1350, RIDGE + s * 3000)
            text("DỐC MÁI 15%", XS[i] + 1700, RIDGE + s * 1800, 200, rot=90)

    for i in (1, 5, 9):
        for y in (RY0, RY1):
            text("MẠCH VÒNG", XS[i] + 1500, y + 270, 250)
            text("DN100", XS[i] + 1500, y - 270, 250)

    chain = (0, *XS, W)
    for a, b in zip(chain, chain[1:]):
        at = (a - 900 if a == 0 else b + 900, -2290) if b - a < 1000 else None
        dim((a, -WALL), (b, -WALL), ((a + b) / 2, -2700), text_at=at)
    dim((0, -WALL), (W, -WALL), (W / 2, -4200))
    chain, xr = (0, *YS, H), W + WALL
    for a, b in zip(chain, chain[1:]):
        at = (xr + 1390, a - 900 if a == 0 else b + 900) if b - a < 1000 else None
        dim((xr, a), (xr, b), (xr + 1800, (a + b) / 2), 90, at)
    dim((xr, 0), (xr, H), (xr + 3300, H / 2), 90)

    text("TỪ NGUỒN CẤP", -2200, 12500 + 350, 300)
    text("PHÒNG 1000 m²", 20000, 14200, 200)
    text("40000 x 25000", 20000, 13800, 200)
    text("MẶT BẰNG SPRINKLER PHÒNG 1000 m² - ỐNG CHÍNH MẠCH VÒNG DN100, NHÁNH THEO CHIỀU DỐC MÁI", W / 2, H + 2600, 800)
    text("BẢN VẼ THỬ NGHIỆM - KHÔNG PHẢI THIẾT KẾ PCCC CHÍNH THỨC", W / 2, H + 1300, 450)

    lx, ly = W + 5500, 19000
    text("CHÚ THÍCH", lx, ly, 700, center=False)
    head(lx + 800, ly - 1600, 2)
    rows = [f"Đầu phun dưới mái, hướng lên ({n} cái)", f"Ống chính mạch vòng DN100, L = {total['RING'] / 1000:.1f} m"]
    poly("FP-MAIN", [(lx, ly - 2800), (lx + 1600, ly - 2800)], width=120)
    for i, dn in enumerate(("DN32", "DN25")):
        layer, _, w = PIPE[dn]
        poly(layer, [(lx, ly - 4000 - 1200 * i), (lx + 1600, ly - 4000 - 1200 * i)], width=w)
        rows.append(f"Ống nhánh {dn}, L = {total[dn] * K / 1000:.1f} m (theo dốc)")
    poly("A-ROOF", [(lx, ly - 6400), (lx + 1600, ly - 6400)])
    arrow(lx, ly - 7600, lx + 1600, ly - 7600)
    rows += ["Đỉnh mái (giữa phòng)", "Chiều dốc mái (hướng xuống)"]
    for i, s in enumerate(rows):
        text(s, lx + 2200, ly - 1600 - 1200 * i, 450, center=False)
    text(f"Ống cấp vào mạch vòng: L = {total['SUPPLY'] / 1000:.2f} m, chưa có DN", lx, ly - 9000, 450, center=False)
    text("Đơn vị: mm", lx, ly - 10100, 450, center=False)

    # Ký hiệu vị trí cắt trên mặt bằng
    for y0, y1 in ((H + 350, H + 900), (-350, -900)):
        poly("A-SECT", [(CUT, y0), (CUT, y1)], width=60)
        arrow(CUT, y1, CUT - 900, y1)
        text("1", CUT + 350, (y0 + y1) / 2, 450)

    # ---- MẶT CẮT 1-1 ----
    mid = SX + RIDGE
    text("MẶT CẮT 1-1: MÁI CHỮ A, ĐỘ DỐC 15%", mid, -7300, 800)
    text("CAO ĐỘ CHÂN MÁI +6.000 LÀ GIẢ ĐỊNH", mid, -8600, 450)
    poly("A-WALL", [sec(-1500, 0), sec(H + 1500, 0)], width=60)
    for a, b in ((0, -WALL), (H, H + WALL)):
        poly("A-WALL", [sec(a, 0), sec(b, 0), sec(b, roof_z(b)), sec(a, roof_z(a))], True)
    ys = (-WALL - OVERHANG, RIDGE, H + WALL + OVERHANG)
    under = [sec(y, roof_z(y)) for y in ys]
    e = poly("A-ROOF", under + [sec(y, roof_z(y) + ROOF_T) for y in reversed(ys)], True)
    e.Linetype = "Continuous"

    zr = pipe_z(RY0)                                    # mạch vòng nằm ngang ở một cao độ
    poly("FP-MAIN", [sec(RY0, zr), sec(RY1, zr)], width=60)
    for y in (RY0, RY1):
        retry(lambda: ms.AddCircle(pt(*sec(y, zr)), 100)).Layer = "FP-MAIN"
        text("DN100", *sec(y + (-500 if y == RY0 else 500), zr - 800), 200)
    text("MẠCH VÒNG DN100 (ĐOẠN PHÍA SAU, ĐI NGANG)", *sec(RIDGE, zr - 300), 200)
    for y_ring, ends in BRANCHES:
        y0 = y_ring
        for k, y in enumerate(ends):
            dn = SIZE[len(ends) - k]
            layer, _, w = PIPE[dn]
            poly(layer, [sec(y0, pipe_z(y0)), sec(y, pipe_z(y))], width=w)
            m = y0 + (y - y0) * 2 / 3
            if 0 < pipe_z(m) - zr < 200:                # sát đoạn ống ngang: chữ xuống dưới ống ngang
                text(dn, *sec(m, zr - 260), 200)
            else:
                text(dn, *sec(m, pipe_z(m) - 300), 200, rot=DEG if m < RIDGE else -DEG)
            y0 = y
    for y in YS:
        retry(lambda: ms.InsertBlock(pt(*sec(y, pipe_z(y))), SEC_BLOCK, 1, 1, 1, 0)).Layer = "FP-SPRINKLER"

    for a, b, rot in ((4000, 1500, DEG), (H - 4000, H - 1500, -DEG)):
        arrow(*sec(a, roof_z(a) + 450), *sec(b, roof_z(b) + 450))
        text("i = 15%", *sec((a + b) / 2, roof_z((a + b) / 2) + 1000), 350, rot=rot)
    text("ĐỈNH MÁI +7.875", *sec(RIDGE, roof_z(RIDGE) + 600), 350)
    for z, s in ((0, "±0.000"), (room.CEIL, "+3.000"), (EAVE, "+6.000")):
        poly("A-SECT", [sec(-3600, z), sec(-1700, z)])
        text(s, *sec(-2650, z + 280), 350)
    for i, s in enumerate(("Khoảng cách đầu phun: 3000 trên mặt bằng = 3034 theo mái dốc",
                           "Ống nhánh song song với mái, trục ống cách mặt dưới mái 350 (giả định)",
                           "Đầu phun hướng lên, tấm hướng dòng cách mái 200 (giả định)",
                           "Phòng 100 m²: đầu phun quay xuống, ống đi trên trần ở cao độ +3.300 (giả định)",
                           "Ống DN65 cấp cho phòng: ngang ra tường ở +5.300, xuống sát tường (giả định)")):
        text(s, *sec(RIDGE, -4400 - 600 * i), 300)

    a, b = YS[2], YS[3]                                 # khoảng cách thực đo theo mái
    e = retry(lambda: ms.AddDimAligned(pt(*sec(a, roof_z(a) + ROOF_T)), pt(*sec(b, roof_z(b) + ROOF_T)),
                                       pt(*sec((a + b) / 2, roof_z((a + b) / 2) + 900))))
    e.Layer, e.StyleName = "FP-DIM", "DIM_TEST_200"
    chain = (0, *YS, H)
    for a, b in zip(chain, chain[1:]):
        at = sec(a - 900 if a == 0 else b + 900, -1290) if b - a < 1000 else None
        dim(sec(a, 0), sec(b, 0), sec((a + b) / 2, -1700), text_at=at)
    dim(sec(0, 0), sec(H, 0), sec(H / 2, -3200))
    e1, top = H + 1200, roof_z(RIDGE)
    dim(sec(H + 1500, 0), sec(e1, EAVE), sec(H + 3000, EAVE / 2), 90)
    dim(sec(e1, EAVE), sec(e1, top), sec(H + 3000, (EAVE + top) / 2), 90)
    dim(sec(H + 1500, 0), sec(e1, top), sec(H + 4500, top / 2), 90)

    def block(name, x, y, scale=1, layer="FP-SPRINKLER", rot=0):
        retry(lambda: ms.InsertBlock(pt(x, y), name, scale, scale, scale, math.radians(rot))).Layer = layer

    def circle(layer, x, y, rad):
        retry(lambda: ms.AddCircle(pt(x, y), rad)).Layer = layer

    def arc(layer, x, y, rad, a0, a1):
        retry(lambda: ms.AddArc(pt(x, y), rad, a0, a1)).Layer = layer

    room.draw(SimpleNamespace(poly=poly, text=text, dim=dim, arrow=arrow, block=block, circle=circle, arc=arc),
              sec, zr, (lx, ly - 11700))


def verify(doc):
    """Đọc ngược từ bản vẽ, đối chiếu yêu cầu."""
    fails = 0

    def check(name, ok, info=""):
        nonlocal fails
        fails += not ok
        print("[OK] " if ok else "[LỖI]", name, info)

    heads, pipes, walls, texts, syms, roof, cut, up = [], [], [], [], [], [], [], []
    down, rheads, hoses = [], [], []
    for i in range(doc.ModelSpace.Count):
        e = doc.ModelSpace.Item(i)
        kind, layer = e.ObjectName, e.Layer
        if kind in ("AcDbText", "AcDbBlockReference"):
            lo, hi = e.GetBoundingBox()
            box = (*lo[:2], *hi[:2])
        if kind == "AcDbText":
            texts.append((e.TextString, box))
        elif kind == "AcDbBlockReference":
            syms.append((layer, box))
            x, y, _ = e.InsertionPoint
            if e.Name == SEC_BLOCK:
                up.append((x - SX, y - SY))
            elif e.Name == room.BLOCK:
                down.append((x - SX, y - SY))
            elif e.Name == room.HOSE:
                if y < SEC_TOP:                         # bỏ mẫu trong chú thích
                    hoses.append((round(x - room.HX), round(y - room.HY)))
            elif y < SEC_TOP and e.Name == room.PLAN_BLOCK:
                rheads.append((round(x - room.PX), round(y - room.PY)))
            elif x < W and e.Name == base.BLOCK:
                heads.append((round(x), round(y)))
        elif kind == "AcDbPolyline":
            c = [round(v) for v in e.Coordinates]
            p = list(zip(c[::2], c[1::2]))
            p = p + p[:1] if e.Closed else p
            if p[0][1] < SEC_TOP or layer in ("A-SECT", "A-PART"):
                cut.append((layer, list(zip(e.Coordinates[::2], e.Coordinates[1::2])), e.Closed))
            elif layer == "A-WALL":
                walls.append((p, e.Area))
            elif layer == "A-ROOF":
                roof.append(p)
            elif p[0][0] < W:
                pipes.append((layer, p, e.Length, e.Closed))

    check("Đơn vị mm", doc.GetVariable("INSUNITS") == 4)
    check("Diện tích phòng 1000 m²", any(abs(a - 1e9) < 1 for _, a in walls))
    check("Đầu phun trong phòng, không trùng", len(set(heads)) == len(heads) == len(XS) * len(YS)
          and all(0 < x < W and 0 < y < H for x, y in heads), len(heads))
    near = {round(min(math.dist(a, b) for b in heads if b != a)) for a in heads}
    check("Khoảng cách đầu phun = 3000", near == {STEP}, near)

    rings = [p for l, p, _, closed in pipes if l == "FP-MAIN" and closed]
    check("Ống chính là một mạch vòng khép kín", len(rings) == 1)
    ring = rings[0]
    supply = [p for l, p, _, closed in pipes if l == "FP-MAIN" and not closed]
    check("Ống cấp nối vào mạch vòng", len(supply) == 1 and on_run(supply[0][-1], ring))

    # Đi từ mạch vòng ra từng nhánh theo đầu mút trùng nhau
    branch = [(l, p) for l, p, _, _ in pipes if l in ("FP-DN25", "FP-DN32")]
    parts = {p[0]: (l, p[1]) for l, p in branch if not on_run(p[0], ring)}
    ends = {p[1] for _, p in branch}
    fed, bad, count = [], [], Counter()
    for l, p in branch:
        if not on_run(p[0], ring):
            continue
        seq, q = [l], p[1]
        fed.append(q)
        while q in parts:
            l2, q = parts[q]
            seq.append(l2)
            fed.append(q)
        count[len(seq)] += 1
        if seq != ["FP-" + SIZE[len(seq) - k] for k in range(len(seq))]:
            bad.append((p[0], seq))
    check("Mọi nhánh nối mạch vòng, đúng cỡ ống", not bad and count == {2: 42, 3: 14}, bad or dict(count))
    check("Đỉnh mái ở giữa phòng", [(-WALL, H / 2), (W + WALL, H / 2)] in roof)
    check("Nhánh song song chiều dốc, không vượt đỉnh mái", all(
        p[0][0] == p[1][0] and (p[0][1] - H / 2) * (p[1][1] - H / 2) >= 0 for _, p in branch))
    check("Mọi đầu phun được cấp nước đúng một lần", sorted(fed) == sorted(heads) and ends == set(heads))
    # Tách: mặt bằng phòng 100 m² / ống dưới mái / phần phòng trên mặt cắt
    rm = [(l, [(x - room.PX, y - room.PY) for x, y in p], c) for l, p, c in cut
          if p[0][1] < SEC_TOP and p[0][0] > room.LEFT]
    insec = [(l, p, c) for l, p, c in cut if p[0][1] < SEC_TOP and p[0][0] < room.LEFT]
    low = [(l, [(x - SX, y - SY) for x, y in p], c) for l, p, c in insec if p[-1][1] - SY < 4500]
    rp = [(l, p) for l, p, _ in insec if l in ("FP-DN25", "FP-DN32") and p[0][1] - SY > 4500]
    feed = [p for l, p, _, _ in pipes if l == "FP-DN65"]
    room.verify(check, rm, rheads, low, down, ring, feed, hoses)
    # Mặt cắt 1-1: so với mặt bằng và độ dốc yêu cầu
    prof = [[(x - SX, y - SY) for x, y in p] for l, p, c in cut if l == "A-ROOF" and c]
    ok = len(prof) == 1
    if ok:
        a, t, b = prof[0][:3]
        ok = (abs((t[1] - a[1]) / (t[0] - a[0]) - 0.15) < 1e-6 and abs((t[1] - b[1]) / (b[0] - t[0]) - 0.15) < 1e-6
              and abs(t[0] - H / 2) < 1 and abs(t[1] - EAVE - 1875) < 1)
    check("Mặt cắt: mái chữ A, hai phía dốc 15%, đỉnh ở giữa cao +1875", ok)
    check("Mặt cắt: đầu phun khớp mặt bằng, cách mái đều",
          sorted(round(y) for y, _ in up) == sorted({y for _, y in heads})
          and all(abs(EAVE + 0.15 * min(y, H - y) - z - PIPE_GAP) < 1 for y, z in up), len(up))
    col = sorted((l, *sorted((p[0][1], p[1][1]))) for l, p in branch if p[0][0] == XS[8])
    sc = sorted((l, *sorted(round(x - SX) for x, _ in p)) for l, p in rp)
    check("Mặt cắt: ống nhánh khớp mặt bằng", col == sc, len(sc))
    check("Mặt cắt: ống nhánh dốc 15%", all(
        abs(abs((p[1][1] - p[0][1]) / (p[1][0] - p[0][0])) - 0.15) < 1e-6
        for _, p in rp))
    length = Counter()
    for l, p, n, closed in pipes:
        length["MẠCH VÒNG" if closed else "ỐNG CẤP" if l == "FP-MAIN" else l] += n / 1000
    print("     Chiều dài (m):", {k: round(v, 2) for k, v in length.items()})

    def edges(p, half=1):
        q = p[:1]                                       # đoạn xiên: chia nhỏ để hộp bao sát ống
        for a, b in zip(p, p[1:]):
            n = 1 if a[0] == b[0] or a[1] == b[1] else math.ceil(math.dist(a, b) / 100)
            q = q + [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
        p = q
        return [(min(a[0], b[0]) - half, min(a[1], b[1]) - half,
                 max(a[0], b[0]) + half, max(a[1], b[1]) + half) for a, b in zip(p, p[1:])]
    other = syms + [("A-WALL", r) for p, _ in walls for r in edges(p)]
    other += [(l, r) for l, p, _, _ in pipes for r in edges(p, 60 if l == "FP-MAIN" else 40)]
    other += [("A-ROOF", r) for p in roof for r in edges(p, 20)]
    other += [(l, r) for l, p, c in cut for r in edges(p + p[:1] if c else p, 40)]
    clash = [(a, b) for i, (a, ra) in enumerate(texts) for b, rb in texts[i + 1:] + other if hit(ra, rb)]
    check("Chữ không chồng lấn", not clash, sorted(set(clash)) or "")
    return fails


def main():
    app = connect()
    doc = new_metric_doc(app)
    setup(doc)
    draw(doc)
    zoom_all(app, doc)
    fails = verify(doc)                                 # đạt rồi mới lưu
    if len(sys.argv) > 1:
        capture(app.HWND, sys.argv[1])
    if fails:
        print(f"KẾT QUẢ: {fails} LỖI - chưa lưu, bản nháp đang mở: {doc.Name}")
        return fails
    path = base.free_name()
    save_as(app, doc, path)
    print("KẾT QUẢ: ĐẠT - đã lưu:", doc.FullName)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
