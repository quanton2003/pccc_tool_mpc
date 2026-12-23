"""Phòng 10000 x 8000, đầu phun cách nhau 3000 mm; nhánh DN25 - DN25 - DN32 (từ đầu xa về ống chính).

    python tools/draw_sprinkler_3m.py [anh.bmp]

Luôn vẽ vào bản vẽ mới và lưu Sprinkler_Test_NN.dwg. BẢN VẼ THỬ NGHIỆM.
"""
import math
import sys
from collections import Counter

import draw_sprinkler_test as base
from acad_com import capture, connect, new_metric_doc, pt, pts2d, retry, save_as, zoom_all

W, H, WALL, STEP = 10000, 8000, 200, 3000
XS = [500 + STEP * i for i in range(4)]
YS = [1000 + STEP * i for i in range(3)]        # từ gần ống chính đến xa
MAIN_Y, MAIN_X0 = 400, -2500
SIZES = ["DN32", "DN25", "DN25"]                # đoạn 1 (sát ống chính) -> đoạn 3 (đầu xa nhất)
PIPE = {"DN25": ("FP-DN25", 30, 40), "DN32": ("FP-DN32", 6, 60)}
R = base.HEAD_R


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

    def text(s, x, y, h=200, center=True, rot=0):
        e = retry(lambda: ms.AddText(s, pt(x, y), h))
        e.Layer, e.StyleName = "FP-TEXT", base.STYLE
        e.Alignment = 10 if center else 9
        e.TextAlignmentPoint = pt(x, y)
        e.Rotation = math.radians(rot)

    def head(x, y):
        retry(lambda: ms.InsertBlock(pt(x, y), base.BLOCK, 1, 1, 1, 0)).Layer = "FP-SPRINKLER"

    def dim(p1, p2, loc, rot=0):
        e = retry(lambda: ms.AddDimRotated(pt(*p1), pt(*p2), pt(*loc), math.radians(rot)))
        e.Layer, e.StyleName = "FP-DIM", base.DIMSTYLE
        return e

    rect(0, 0, W, H)
    rect(-WALL, -WALL, W + WALL, H + WALL)
    poly("FP-MAIN", [(MAIN_X0, MAIN_Y), (XS[-1], MAIN_Y)], width=80)
    total = Counter()
    n = 0
    for x in XS:
        y0 = MAIN_Y
        for y, dn in zip(YS, SIZES):
            layer, _, w = PIPE[dn]
            total[dn] += poly(layer, [(x, y0), (x, y)], width=w).Length
            lo, hi = y0 + (40 if y0 == MAIN_Y else R), y - R
            text(dn, x - 160, (lo + hi) / 2, 110 if dn == "DN32" else 150, rot=90)
            y0 = y
        for y in YS:
            n += 1
            head(x, y)
            # cột sát tường phải: đặt mã bên trái để không đè lên tường
            text(f"SP-{n:02d}", x + (-450 if x == XS[-1] else 450), y + 200, 150)

    chain = (0, *XS, W)
    for a, b in zip(chain, chain[1:]):
        d = dim((a, -WALL), (b, -WALL), ((a + b) / 2, -1000))
        if b - a < 1000:                        # ô hẹp: đưa số ra ngoài, tránh dính số bên cạnh
            d.TextMovement = 2                  # acDimTextMoveNoLeader
            d.TextPosition = pt(a - 500 if a == 0 else b + 500, -1000 + 205)
    dim((0, -WALL), (W, -WALL), (W / 2, -1700))
    chain, xr = (0, *YS, H), W + WALL
    for a, b in zip(chain, chain[1:]):
        dim((xr, a), (xr, b), (xr + 800, (a + b) / 2), 90)
    dim((xr, 0), (xr, H), (xr + 1500, H / 2), 90)

    text("PHÒNG 10000 x 8000 mm", 5000, 4700, 160)
    text("ỐNG CHÍNH", 5000, MAIN_Y + 200, 150)
    text("TỪ NGUỒN CẤP", -1400, MAIN_Y + 230)
    text("BỐ TRÍ SPRINKLER - KHOẢNG CÁCH 3000 mm", W / 2, 9250, 350)
    text("BẢN VẼ THỬ NGHIỆM - KHÔNG PHẢI THIẾT KẾ PCCC CHÍNH THỨC", W / 2, 8700)

    lx, ly = 12700, 6800
    text("CHÚ THÍCH", lx, ly, 300, center=False)
    head(lx + 400, ly - 700)
    rows = [f"Đầu phun sprinkler ({n} cái)"]
    for i, (dn, (layer, _, w)) in enumerate(PIPE.items()):
        poly(layer, [(lx, ly - 1300 - 600 * i), (lx + 800, ly - 1300 - 600 * i)], width=w)
        rows.append(f"Ống nhánh {dn}, L = {total[dn] / 1000:.1f} m")
    poly("FP-MAIN", [(lx, ly - 2500), (lx + 800, ly - 2500)], width=80)
    rows.append("Ống chính (chưa có DN)")
    for i, s in enumerate(rows):
        text(s, lx + 1100, ly - 700 - 600 * i, center=False)
    text("Đơn vị: mm", lx, ly - 3200, center=False)


def verify(doc):
    ents = [doc.ModelSpace.Item(i) for i in range(doc.ModelSpace.Count)]
    fails = 0

    def check(name, ok, info=""):
        nonlocal fails
        fails += not ok
        print("[OK] " if ok else "[LỖI]", name, info)

    heads = sorted((round(e.InsertionPoint[0]), round(e.InsertionPoint[1])) for e in ents
                   if e.ObjectName == "AcDbBlockReference" and e.InsertionPoint[0] < W)
    check("Đơn vị mm", doc.GetVariable("INSUNITS") == 4)
    check("12 đầu phun trong phòng", len(set(heads)) == len(heads) == 12
          and all(0 < x < W and 0 < y < H for x, y in heads), len(heads))
    near = {round(min(math.dist(a, b) for b in heads if b != a)) for a in heads}
    check("Khoảng cách đầu phun = 3000", near == {STEP}, near)

    lines = [(e.Layer, tuple(round(v) for v in e.Coordinates), e.Length) for e in ents
             if e.ObjectName == "AcDbPolyline" and e.Layer.startswith("FP-") and e.Coordinates[0] < W]
    for x in XS:
        run = sorted((c[1], c[3], l) for l, c, _ in lines if l != "FP-MAIN" and c[0] == c[2] == x)
        ok = (run[0][0] == MAIN_Y and all(a[1] == b[0] for a, b in zip(run, run[1:]))
              and [r[1] for r in run] == YS and [r[2] for r in run] == ["FP-" + s for s in SIZES])
        check(f"Nhánh x={x}: liền mạch, từ xa về DN25-DN25-DN32", ok)
    length = Counter()
    for l, _, n in lines:
        length[l] += n
    print("     Chiều dài (m):", {k: round(v / 1000, 2) for k, v in length.items()})

    box = lambda e: e.GetBoundingBox()
    texts = [(e.TextString, *box(e)) for e in ents if e.ObjectName == "AcDbText"]
    other = [(e.Layer, *box(e)) for e in ents if e.ObjectName == "AcDbBlockReference"
             or e.ObjectName == "AcDbPolyline" and e.Layer.startswith("FP-")]
    for e in ents:                               # 4 cạnh của từng đường tường
        if e.ObjectName == "AcDbPolyline" and e.Layer == "A-WALL":
            c = [(*e.Coordinates[i:i + 2], 0) for i in range(0, 8, 2)]
            other += [("A-WALL", tuple(map(min, a, b)), tuple(map(max, a, b)))
                      for a, b in zip(c, c[1:] + c[:1])]
    hit = lambda a, b: all(a[1][k] < b[2][k] and b[1][k] < a[2][k] for k in (0, 1))
    clash = [(a[0], b[0]) for i, a in enumerate(texts) for b in texts[i + 1:] + other if hit(a, b)]
    check("Chữ không chồng lấn", not clash, clash or "")
    return fails


def main():
    app = connect()
    doc = new_metric_doc(app)
    base.setup(doc)
    for layer, color, _ in PIPE.values():
        doc.Layers.Add(layer).color = color
    doc.Layers.Item("FP-BRANCH").Delete()       # thay bằng layer theo đường kính
    draw(doc)
    zoom_all(app, doc)
    path = base.free_name()
    save_as(app, doc, path)
    print("Đã lưu:", doc.FullName)
    fails = verify(doc)
    if len(sys.argv) > 1:
        capture(app.HWND, sys.argv[1])
    print("KẾT QUẢ:", "ĐẠT" if not fails else f"{fails} LỖI")
    return fails


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
