"""Phòng 15 x 20 m (lọt lòng), cao 3,6 m, tường xây 110, 1 cửa thoát nạn 900 x 2200.

    python draw_room_15x20.py [--new] [anh.bmp]

Vẽ mặt bằng + mặt cắt 1-1 (nhìn về phía cửa), tự kiểm tra, đạt mới lưu Room_15x20_NN.dwg.
GIẢ ĐỊNH: kích thước là lọt lòng; cửa ở giữa tường dài 20 m, mở ra ngoài.
"""
import math
import sys
from collections import Counter
from types import SimpleNamespace

import pythoncom
from win32com.client import VARIANT

from acad_com import (capture, connect, is_blank, new_metric_doc, pt, pts2d, retry, save_as,
                      wait_ready, zoom_all)
from draw_sprinkler_test import (AC_MIDDLE_CENTER, AC_MIDDLE_LEFT, DIMSTYLE, OUT_DIR, STYLE,
                                 setup)

L, B, HT, T = 20000, 15000, 3600, 110       # dài (trục X), rộng (trục Y), cao, dày tường
DW, DH = 900, 2200                          # cửa rộng x cao
DX = (L - DW) / 2                           # mép trái cửa
SY = -7800                                  # cao độ sàn +-0.000 trên mặt cắt
EXTRA = {"A-DOOR": (4, 35), "A-HATCH": (8, 13), "A-SYMB": (6, 35)}
WALL_PLAN = [(DX, B), (0, B), (0, 0), (L, 0), (L, B), (DX + DW, B), (DX + DW, B + T),
             (L + T, B + T), (L + T, -T), (-T, -T), (-T, B + T), (DX, B + T)]


def draw(doc, cut=B / 2, SY=SY, shift=0, plain=True):
    """plain=False: bỏ chữ trong phòng, tiêu đề, ghi chú (script khác tự đặt).
    shift: đẩy kích thước tổng ra ngoài để chừa chỗ. Trả về các hàm vẽ để dùng tiếp."""
    ms = doc.ModelSpace
    for name, (color, lw) in EXTRA.items():
        lay = doc.Layers.Add(name)
        lay.color, lay.Lineweight = color, lw

    def add(layer, fn):
        e = retry(fn)
        e.Layer = layer
        return e

    def poly(layer, pts, closed=False, width=0):
        e = add(layer, lambda: ms.AddLightWeightPolyline(pts2d(pts)))
        e.Closed = closed
        if width:
            e.ConstantWidth = width
        return e

    def rect(layer, x0, y0, x1, y1):
        return poly(layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)

    def line(layer, a, b):
        return add(layer, lambda: ms.AddLine(pt(*a), pt(*b)))

    def text(s, x, y, h=250, align=AC_MIDDLE_CENTER, rot=0):
        e = add("FP-TEXT", lambda: ms.AddText(s, pt(x, y), h))
        e.StyleName = STYLE
        e.Alignment = align
        e.TextAlignmentPoint = pt(x, y)
        e.Rotation = math.radians(rot)

    def dim(p1, p2, loc, rot=0):
        e = add("FP-DIM", lambda: ms.AddDimRotated(pt(*p1), pt(*p2), pt(*loc), math.radians(rot)))
        e.StyleName = DIMSTYLE

    def hatch(boundary):
        h = add("A-HATCH", lambda: ms.AddHatch(1, "ANSI31", True))
        h.PatternScale = 20
        h.AppendOuterLoop(VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [boundary]))
        h.Evaluate()

    # ---- Mặt bằng
    hatch(poly("A-WALL", WALL_PLAN, True))
    y = B + T
    rect("A-DOOR", DX, y, DX + 40, y + DW)                       # cánh mở 90 độ ra ngoài
    add("A-DOOR", lambda: ms.AddArc(pt(DX, y), DW, 0, math.pi / 2))
    if plain:
        text("PHÒNG 15 x 20 m", L / 2, 6300, 400)
        text("Diện tích 300 m² - Cao 3,6 m", L / 2, 5650)
        text("CỬA THOÁT NẠN 900 x 2200", L / 2, 12300)
        poly("A-SYMB", [(L / 2, 12700), (L / 2, 14000)], width=40)   # hướng thoát nạn
        e = poly("A-SYMB", [(L / 2, 14000), (L / 2, 14500)])
        e.SetWidth(0, 250, 0)

    # Kích thước: chuỗi cửa ở trên, tổng ở dưới và bên phải
    for a, b in ((0, DX), (DX, DX + DW), (DX + DW, L)):
        dim((a, y), (b, y), ((a + b) / 2, y + 1500))
    dim((0, -T), (L, -T), (L / 2, -1100 - shift))
    dim((-T, -T), (L + T, -T), (L / 2, -1900 - shift))
    xr = L + T
    dim((xr, 0), (xr, B), (xr + 1700 + shift, B / 2), 90)
    dim((xr, -T), (xr, B + T), (xr + 2500 + shift, B / 2), 90)

    if plain:
        line("FP-TEXT", (-T / 2, 2500), (700, 3200))                 # ghi chú bề dày tường
        line("FP-TEXT", (700, 3200), (900, 3200))
        text("Tường xây 110", 1000, 3200, align=AC_MIDDLE_LEFT)

    for x0, x1, xt in ((-900, -300, -600), (xr + 300, xr + 900, xr + 600)):   # vệt cắt 1-1
        poly("A-SYMB", [(x0, cut), (x1, cut)], width=60)
        a = poly("A-SYMB", [(xt, cut), (xt, cut + 600)])
        a.SetWidth(0, 200, 0)
        text("1", xt, cut - 400, 350)

    text("MẶT BẰNG PHÒNG", L / 2, -2750 - shift, 400)

    # ---- Mặt cắt 1-1, nhìn về tường có cửa; cùng trục X với mặt bằng
    for x in (-T, L):
        hatch(rect("A-WALL", x, SY, x + T, SY + HT))
    line("A-WALL", (-900, SY), (L + 900, SY))
    line("A-WALL", (-T, SY + HT), (L + T, SY + HT))
    rect("A-DOOR", DX, SY, DX + DW, SY + DH)
    dim((DX, SY), (DX, SY + DH), (DX - 700, SY + DH / 2), 90)
    dim((DX, SY + DH), (DX + DW, SY + DH), (L / 2, SY + DH + 500))
    dim((xr, SY), (xr, SY + HT), (xr + 1700, SY + HT / 2), 90)
    for z, s in ((0, "±0,000"), (HT, "+3,600")):                 # ký hiệu cao độ
        yy = SY + z
        poly("A-SYMB", [(-1500, yy), (-1650, yy + 200), (-1350, yy + 200)], True)
        line("A-SYMB", (-1900, yy), (-1000, yy))
        text(s, -1500, yy + 480)
    dim((0, SY), (L, SY), (L / 2, SY - 900))
    text("MẶT CẮT 1-1", L / 2, SY - 1750, 400)

    api = SimpleNamespace(ms=ms, add=add, poly=poly, rect=rect, line=line, text=text, dim=dim)
    if not plain:
        return api

    # ---- Tên và ghi chú
    text("PHÒNG 15 x 20 x 3,6 m - TƯỜNG XÂY 110", L / 2, B + 3300, 500)
    text("BẢN VẼ THỬ NGHIỆM", L / 2, B + 2500)
    nx = L + 4300
    text("GHI CHÚ", nx, SY + HT, 350, AC_MIDDLE_LEFT)
    for i, s in enumerate(("Đơn vị: mm; cao độ: m", "Kích thước phòng tính lọt lòng",
                           "Tường xây dày 110 (chưa kể trát)",
                           "Cửa thoát nạn mở ra ngoài",
                           "Vị trí cửa: giữa tường 20 m (giả định)")):
        text(f"{i + 1}. {s}", nx, SY + HT - 700 - 500 * i, 250, AC_MIDDLE_LEFT)
    return api


def verify(doc, extra_dims=(), layers=("A-SYMB", "A-DOOR")):
    ents = [doc.ModelSpace.Item(i) for i in range(doc.ModelSpace.Count)]
    fails = 0

    def check(name, ok, info=""):
        nonlocal fails
        fails += not ok
        print("[OK] " if ok else "[LỖI]", name, info)

    def of(kind, layer=None):
        return [e for e in ents if e.ObjectName == kind and layer in (None, e.Layer)]

    check("Đơn vị mm", (doc.GetVariable("INSUNITS"), doc.GetVariable("MEASUREMENT")) == (4, 1))
    walls = of("AcDbPolyline", "A-WALL")
    area = (L + 2 * T) * (B + 2 * T) - L * B - DW * T
    plan = [w for w in walls if abs(w.Area - area) < 1]
    check("Tường mặt bằng dày 110, chừa cửa 900", len(plan) == 1 and plan[0].Closed, f"{area:.0f} mm²")
    check("2 tường mặt cắt 110 x 3600", sum(abs(w.Area - T * HT) < 1 for w in walls) == 2)
    check("Cửa 900 x 2200", sum(abs(d.Area - DW * DH) < 1 for d in of("AcDbPolyline", "A-DOOR")) == 1)
    got = Counter(round(d.Measurement) for d in of("AcDbRotatedDimension"))
    want = Counter([9550, 900, 9550, L, L + 2 * T, B, B + 2 * T, DH, DW, HT, L, *extra_dims])
    check("Kích thước", got == want, dict(got))
    boxes = [(t.TextString, *t.GetBoundingBox()) for t in of("AcDbText")]
    n = len(boxes)
    boxes += [(e.ObjectName + " " + e.Layer, *e.GetBoundingBox()) for e in ents
              if e.Layer in layers]
    # Khung bao kích thước gồm cả đường gióng nên chỉ xét chữ với chữ/ký hiệu; DIM xem bằng ảnh
    clash = [(boxes[i][0], boxes[j][0]) for i in range(n) for j in range(i + 1, len(boxes))
             if all(boxes[i][1][k] < boxes[j][2][k] + 50 and boxes[j][1][k] < boxes[i][2][k] + 50
                    for k in (0, 1))]
    check("Chữ không chồng lấn", not clash, clash or "")
    return fails


def main():
    app = connect()
    doc = new_metric_doc(app) if "--new" in sys.argv else app.ActiveDocument
    if not is_blank(doc):
        raise SystemExit(f"DỪNG: '{doc.Name}' không phải bản vẽ trắng. Dùng --new.")
    doc.StartUndoMark()
    try:
        setup(doc)
        draw(doc)
    finally:
        doc.EndUndoMark()
    wait_ready(app, doc)
    zoom_all(app, doc)
    fails = verify(doc)
    if not fails:
        i = 1
        while (p := OUT_DIR / f"Room_15x20_{i:02d}.dwg").exists():
            i += 1
        save_as(app, doc, p)
        print("Đã lưu:", doc.FullName, "| số đối tượng:", doc.ModelSpace.Count)
    for a in sys.argv[1:]:
        if a.lower().endswith(".bmp"):
            print("Chụp cửa sổ:", capture(app.HWND, a))
    print("KẾT QUẢ:", "ĐẠT" if not fails else f"{fails} LỖI (chưa lưu)")
    return fails


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
