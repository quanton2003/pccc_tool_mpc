"""Vẽ mặt bằng phòng 10000 x 8000 mm với 6 sprinkler vào AutoCAD đang mở.

    python draw_sprinkler_test.py         # chỉ vẽ nếu bản vẽ hiện hành trắng
    python draw_sprinkler_test.py --new   # tạo bản vẽ mới rồi vẽ

BẢN VẼ THỬ NGHIỆM - không phải thiết kế PCCC chính thức.
"""
import math
import sys
from pathlib import Path

from acad_com import connect, is_blank, new_metric_doc, pt, pts2d, retry

OUT_DIR = Path(__file__).resolve().parent.parent
W, H, WALL = 10000, 8000, 200
XS, YS = (1700, 5000, 8300), (2000, 6000)   # vị trí đầu phun
MAIN_Y, MAIN_X0 = 4000, -2500
HEAD_R = 150
BLOCK, STYLE, DIMSTYLE = "SPRINKLER_TEST", "VN_ARIAL", "DIM_TEST_100"

# tên: (màu ACI, nét in 1/100 mm)
LAYERS = {
    "A-WALL": (7, 50),
    "FP-MAIN": (1, 70),
    "FP-BRANCH": (30, 40),
    "FP-SPRINKLER": (4, 30),
    "FP-DIM": (3, 18),
    "FP-TEXT": (2, 25),
}
AC_MIDDLE_LEFT, AC_MIDDLE_CENTER = 9, 10


def setup(doc):
    doc.SetVariable("INSUNITS", 4)      # mm
    doc.SetVariable("MEASUREMENT", 1)   # hệ mét

    for name, (color, lw) in LAYERS.items():
        layer = doc.Layers.Add(name)
        layer.color = color
        layer.Lineweight = lw

    style = doc.TextStyles.Add(STYLE)
    style.SetFont("Arial", False, False, 0, 34)   # hiển thị đúng tiếng Việt

    # Đặt biến DIM -> chụp vào dimstyle mới; ISO-25 có sẵn không bị sửa
    for var, val in {"DIMSCALE": 100.0, "DIMTXT": 2.5, "DIMASZ": 2.0, "DIMEXO": 1.0,
                     "DIMEXE": 1.25, "DIMGAP": 0.8, "DIMDEC": 0, "DIMTAD": 1,
                     "DIMTIH": 0, "DIMTOH": 0, "DIMTXSTY": STYLE}.items():
        doc.SetVariable(var, val)
    ds = doc.DimStyles.Add(DIMSTYLE)
    ds.CopyFrom(doc)
    doc.ActiveDimStyle = ds

    blk = doc.Blocks.Add(pt(0, 0), BLOCK)         # đối tượng ở layer 0 -> theo layer khi chèn
    blk.AddCircle(pt(0, 0), HEAD_R)
    blk.AddLine(pt(-HEAD_R, 0), pt(HEAD_R, 0))
    blk.AddLine(pt(0, -HEAD_R), pt(0, HEAD_R))


def draw(doc):
    ms = doc.ModelSpace

    def add(layer, fn):
        ent = retry(fn)
        ent.Layer = layer
        return ent

    def poly(layer, points, closed=False, width=0):
        e = add(layer, lambda: ms.AddLightWeightPolyline(pts2d(points)))
        e.Closed = closed
        if width:
            e.ConstantWidth = width
        return e

    def rect(layer, x0, y0, x1, y1):
        return poly(layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True)

    def text(s, x, y, h=200, align=AC_MIDDLE_LEFT, rot=0):
        e = add("FP-TEXT", lambda: ms.AddText(s, pt(x, y), h))
        e.StyleName = STYLE
        e.Alignment = align
        e.TextAlignmentPoint = pt(x, y)
        e.Rotation = math.radians(rot)
        return e

    def head(x, y):
        return add("FP-SPRINKLER", lambda: ms.InsertBlock(pt(x, y), BLOCK, 1, 1, 1, 0))

    def dim(p1, p2, loc, rot=0):
        e = add("FP-DIM", lambda: ms.AddDimRotated(pt(*p1), pt(*p2), pt(*loc), math.radians(rot)))
        e.StyleName = DIMSTYLE

    # Tường: mép trong đúng 10000 x 8000
    rect("A-WALL", 0, 0, W, H)
    rect("A-WALL", -WALL, -WALL, W + WALL, H + WALL)

    # Ống chính, ống nhánh (nhánh dừng ở mép đầu phun), đầu phun
    poly("FP-MAIN", [(MAIN_X0, MAIN_Y), (XS[-1], MAIN_Y)], width=80)
    for x in XS:
        poly("FP-BRANCH", [(x, YS[0] + HEAD_R), (x, YS[1] - HEAD_R)], width=40)
        text("ỐNG NHÁNH", x - 200, 5000, 150, align=AC_MIDDLE_CENTER, rot=90)
    n = 0
    for y in reversed(YS):
        for x in XS:
            n += 1
            head(x, y)
            text(f"SP-{n:02d}", x + 230, y + 220)

    # Kích thước: chuỗi + tổng
    chain = (0, *XS, W)
    for a, b in zip(chain, chain[1:]):
        dim((a, -WALL), (b, -WALL), ((a + b) / 2, -1000))
    dim((0, -WALL), (W, -WALL), (W / 2, -1700))
    chain, xr = (0, *YS, H), W + WALL
    for a, b in zip(chain, chain[1:]):
        dim((xr, a), (xr, b), (xr + 800, (a + b) / 2), 90)
    dim((xr, 0), (xr, H), (xr + 1500, H / 2), 90)

    # Chú thích
    text("PHÒNG THỬ NGHIỆM", 3350, 3200, align=AC_MIDDLE_CENTER)
    text("10000 x 8000 mm", 3350, 2850, align=AC_MIDDLE_CENTER)
    text("ỐNG CHÍNH", 6650, MAIN_Y + 230, align=AC_MIDDLE_CENTER)
    text("TỪ NGUỒN CẤP", -1400, MAIN_Y + 230, align=AC_MIDDLE_CENTER)
    text("MẶT BẰNG BỐ TRÍ SPRINKLER", W / 2, 9250, 400, AC_MIDDLE_CENTER)
    text("BẢN VẼ THỬ NGHIỆM - KHÔNG PHẢI THIẾT KẾ PCCC CHÍNH THỨC",
         W / 2, 8700, 200, AC_MIDDLE_CENTER)

    lx, ly = 12700, 6800
    text("CHÚ THÍCH", lx, ly, 300)
    head(lx + 400, ly - 700)
    poly("FP-MAIN", [(lx, ly - 1300), (lx + 800, ly - 1300)], width=80)
    poly("FP-BRANCH", [(lx, ly - 1900), (lx + 800, ly - 1900)], width=40)
    rect("A-WALL", lx, ly - 2600, lx + 800, ly - 2400)
    for i, s in enumerate(("Đầu phun sprinkler (6 cái)", "Đường ống chính",
                           "Đường ống nhánh", "Tường")):
        text(s, lx + 1100, ly - 700 - 600 * i)
    text("Đơn vị: mm", lx, ly - 3200)


def free_name():
    i = 1
    while (p := OUT_DIR / f"Sprinkler_Test_{i:02d}.dwg").exists():
        i += 1
    return p                                       # không bao giờ ghi đè file cũ


def main():
    app = connect()
    doc = new_metric_doc(app) if "--new" in sys.argv else app.ActiveDocument
    if not is_blank(doc):
        raise SystemExit(f"DỪNG: '{doc.Name}' không phải bản vẽ trắng. Dùng --new để tạo bản mới.")
    print("Bản vẽ trắng:", doc.Name)
    doc.StartUndoMark()
    try:
        setup(doc)
        draw(doc)
    finally:
        doc.EndUndoMark()
    doc.Regen(1)
    app.ZoomExtents()
    app.ZoomScaled(0.88, 1)   # acZoomScaledRelative: chừa lề cho thanh điều hướng/ViewCube
    path = free_name()
    retry(lambda: doc.SaveAs(str(path)))
    print("Đã lưu:", doc.FullName, "| số đối tượng:", doc.ModelSpace.Count)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
