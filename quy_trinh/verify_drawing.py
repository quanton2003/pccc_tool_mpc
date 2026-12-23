"""Đọc ngược bản vẽ hiện hành trong AutoCAD, đối chiếu yêu cầu và chụp cửa sổ (chỉ đọc)."""
import sys
from collections import Counter

from acad_com import capture, connect
from draw_sprinkler_test import (BLOCK, DIMSTYLE, H, HEAD_R, LAYERS, MAIN_X0, MAIN_Y,
                                 OUT_DIR, W, XS, YS)


def main():
    app = connect()
    doc = app.ActiveDocument
    ents = [doc.ModelSpace.Item(i) for i in range(doc.ModelSpace.Count)]
    by = {}
    for e in ents:
        by.setdefault(e.ObjectName, []).append(e)
    print("File:", doc.FullName)
    print("Theo layer:", dict(Counter(e.Layer for e in ents)))
    print("Theo loại:", {k: len(v) for k, v in by.items()})
    fails = 0

    def check(name, ok, info=""):
        nonlocal fails
        fails += not ok
        print("[OK] " if ok else "[LỖI]", name, info)

    def r(seq):
        return tuple(round(v, 3) for v in seq)

    units = doc.GetVariable("INSUNITS"), doc.GetVariable("MEASUREMENT")
    check("Đơn vị mm, hệ mét", units == (4, 1), units)
    layers = {l.Name: l.color for l in doc.Layers}
    check("Layer và màu", all(layers.get(n) == c for n, (c, _) in LAYERS.items()), layers)
    check("Không vẽ trên layer 0", all(e.Layer in LAYERS for e in ents))

    polys = by.get("AcDbPolyline", [])
    coords = {(p.Layer, r(p.Coordinates)) for p in polys}
    room = [p for p in polys if p.Layer == "A-WALL" and p.Closed
            and r(p.Coordinates) == (0, 0, W, 0, W, H, 0, H)]
    check("Phòng 10000 x 8000", len(room) == 1 and room[0].Area == W * H)
    heads = sorted(r(b.InsertionPoint)[:2] for b in by.get("AcDbBlockReference", [])
                   if b.Name == BLOCK and 0 < b.InsertionPoint[0] < W)
    check("6 đầu phun đúng vị trí", heads == sorted((x, y) for x in XS for y in YS), heads)
    check("Ống chính", ("FP-MAIN", (MAIN_X0, MAIN_Y, XS[-1], MAIN_Y)) in coords)
    check("3 ống nhánh nối 2 đầu phun và cắt ống chính", all(
        ("FP-BRANCH", (x, YS[0] + HEAD_R, x, YS[1] - HEAD_R)) in coords for x in XS))

    dims = by.get("AcDbRotatedDimension", [])
    want = Counter([1700, 3300, 3300, 1700, W, 2000, 4000, 2000, H])
    got = Counter(round(d.Measurement) for d in dims)
    check("Kích thước", got == want and all(d.StyleName == DIMSTYLE for d in dims), dict(got))

    # Chữ phải cách chữ khác, đường ống và đầu phun ít nhất GAP mm
    GAP = 50
    texts = by.get("AcDbText", [])
    boxes = [(t.TextString, *t.GetBoundingBox()) for t in texts]
    boxes += [(p.Layer, *p.GetBoundingBox()) for p in polys if p.Layer.startswith("FP-")]
    boxes += [(BLOCK, *b.GetBoundingBox()) for b in by.get("AcDbBlockReference", [])]

    def hit(a, b):
        return all(a[1][k] < b[2][k] + GAP and b[1][k] < a[2][k] + GAP for k in (0, 1))
    n = len(texts)
    clash = [(boxes[i][0], boxes[j][0]) for i in range(n) for j in range(i + 1, len(boxes))
             if hit(boxes[i], boxes[j])]
    check("Chữ không chồng lấn", not clash, clash or "")
    check("Không có ký tự lỗi '?'", not any("?" in t.TextString for t in texts))

    lo, hi = doc.GetVariable("EXTMIN"), doc.GetVariable("EXTMAX")
    c, vh = doc.GetVariable("VIEWCTR"), doc.GetVariable("VIEWSIZE")
    sx, sy = doc.GetVariable("SCREENSIZE")
    vw = vh * sx / sy
    check("Zoom Extents thấy toàn bộ",
          c[0] - vw / 2 <= lo[0] and c[0] + vw / 2 >= hi[0]
          and c[1] - vh / 2 <= lo[1] and c[1] + vh / 2 >= hi[1], (r(lo), r(hi)))
    check("Đã lưu file", bool(doc.FullName) and doc.Saved)

    if len(sys.argv) > 1:
        print("Chụp cửa sổ:", capture(app.HWND, sys.argv[1]), sys.argv[1])
    print("KẾT QUẢ:", "ĐẠT" if not fails else f"{fails} LỖI")
    return fails


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
