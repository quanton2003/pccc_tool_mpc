"""Sprinkler 3 x 3 m + 2 họng nước vách tường cho phòng 15 x 20 x 3,6 m.

    python draw_room_15x20_fp.py [--new] [anh.bmp]

Trục DN100, nhánh DN50-DN32-DN25, đầu phun K=11.2, ống thép tráng kẽm.
Tự kiểm tra, đạt mới lưu Room_15x20_SPR_NN.dwg. BẢN VẼ THỬ NGHIỆM.
GIẢ ĐỊNH: đầu phun quay lên, cao độ ống, nguồn cấp từ bên trái, vị trí tủ họng nước.
"""
import math
import sys

import draw_room_15x20 as room
from acad_com import capture, connect, is_blank, new_metric_doc, pt, retry, save_as, wait_ready, zoom_all
from draw_room_15x20 import B, HT, L, T
from draw_sprinkler_test import AC_MIDDLE_LEFT, BLOCK, HEAD_R, OUT_DIR, setup

S = 3000
XS = [1000 + S * i for i in range(7)]
YS = [1500 + S * i for i in range(5)]
MAIN_Y, MAIN_X0 = 6000, -3500               # trục chính nằm giữa 2 hàng đầu phun
Z_PIPE, Z_HEAD, Z_VT = 3300, 3450, 1250     # tim ống, tấm hắt nước (cách trần 150), tâm họng nước
HOSE_R = 20000
CAB_W, CAB_D = 600, 180
VTS = [(8000, B, B - CAB_D), (12000, 0, CAB_D)]   # x, mặt tường, đầu ống
BY_HEADS = {1: "DN25", 2: "DN32", 3: "DN50"}       # số đầu phun phía sau -> cỡ ống nhánh
PIPE = {"DN25": ("FP-BRANCH-DN25", 30, 35), "DN32": ("FP-BRANCH-DN32", 150, 50),
        "DN50": ("FP-BRANCH-DN50", 210, 70), "DN100": ("FP-MAIN", 1, 114)}  # layer, màu, bề rộng
CUT, SY, SHIFT = 5000, -8900, 800


def segments():
    """(cỡ, x, y gần trục, y xa trục) của mọi đoạn ống nhánh."""
    out = []
    for x in XS:
        for ys in ([y for y in YS if y > MAIN_Y], [y for y in reversed(YS) if y < MAIN_Y]):
            for i, (a, b) in enumerate(zip([MAIN_Y, *ys], ys)):
                out.append((BY_HEADS[len(ys) - i], x, a, b))
    return out


def quantities():
    q = dict.fromkeys(PIPE, 0)
    for dn, _, a, b in segments():
        q[dn] += abs(b - a)
    q["DN25"] += len(XS) * len(YS) * (Z_HEAD - Z_PIPE)
    q["DN50"] += sum(abs(ye - MAIN_Y) + Z_PIPE - Z_VT for _, _, ye in VTS)
    q["DN100"] = XS[-1] - MAIN_X0
    return q


def draw_fp(doc, a):
    for name, color, _ in PIPE.values():
        doc.Layers.Add(name).color = color
    lay = doc.Layers.Add("FP-HYDRANT")
    lay.color, lay.Lineweight = 1, 35

    def pipe(dn, pts):
        a.poly(PIPE[dn][0], pts, width=PIPE[dn][2])

    def head(x, y):
        a.add("FP-SPRINKLER", lambda: a.ms.InsertBlock(pt(x, y), BLOCK, 1, 1, 1, 0))

    def cabinet(x0, y0, x1, y1):
        a.rect("FP-HYDRANT", x0, y0, x1, y1)
        a.line("FP-HYDRANT", (x0, y0), (x1, y1))
        a.line("FP-HYDRANT", (x0, y1), (x1, y0))

    def valve(x, y):
        a.poly("FP-HYDRANT", [(x - 250, y - 180), (x - 250, y + 180), (x + 250, y - 180),
                              (x + 250, y + 180)], True)

    # ---- Mặt bằng: ống dừng ở mép đầu phun
    pipe("DN100", [(MAIN_X0, MAIN_Y), (XS[-1], MAIN_Y)])
    for dn, x, y0, y1 in segments():
        d = HEAD_R if y1 > y0 else -HEAD_R
        pipe(dn, [(x, y0 if y0 == MAIN_Y else y0 + d), (x, y1 - d)])
        a.text(dn, x - 200, (y0 + y1) / 2, 170, rot=90)
    for x in XS:
        for y in YS:
            head(x, y)
    for i, (x, yw, ye) in enumerate(VTS):
        pipe("DN50", [(x, MAIN_Y), (x, ye)])
        cabinet(x - CAB_W / 2, min(yw, ye), x + CAB_W / 2, max(yw, ye))
        a.text("DN50", x - 200, (MAIN_Y + ye) / 2, 170, rot=90)
        a.text(f"VT{i + 1} - DN50", x + (1300 if i else -1300), 300 if i else B - 300, 200)
    for x in (2500, 17500):
        a.text("DN100", x, MAIN_Y + 260, 220)
    valve(-2200, MAIN_Y)
    a.text("TỪ NGUỒN CẤP", -2900, MAIN_Y + 800, 200)
    a.text("DN100", -2900, MAIN_Y + 450, 200)
    a.text("PHÒNG 15 x 20 m", 14450, 9200, 200)
    a.text("300 m² - Cao 3,6 m", 14450, 8850, 170)
    a.text("CỬA THOÁT NẠN 900 x 2200", 10800, B + T + 600, 200, AC_MIDDLE_LEFT)
    a.poly("A-SYMB", [(L / 2, 13850), (L / 2, 14450)], width=40)
    a.poly("A-SYMB", [(L / 2, 14450), (L / 2, 14900)]).SetWidth(0, 220, 0)

    c = [0, *XS, L]
    for p, q in zip(c, c[1:]):
        a.dim((p, -T), (q, -T), ((p + q) / 2, -1100))
    c, xr = [0, *YS, B], L + T
    for p, q in zip(c, c[1:]):
        a.dim((xr, p), (xr, q), (xr + 1700, (p + q) / 2), 90)

    # ---- Mặt cắt 1-1: trục chính, đầu phun quay lên, tủ VT1 trên tường có cửa
    z = SY + Z_PIPE
    pipe("DN100", [(MAIN_X0, z), (XS[-1], z)])
    for x in XS:
        a.line("FP-SPRINKLER", (x, z), (x, SY + Z_HEAD))
        a.line("FP-SPRINKLER", (x - 80, SY + Z_HEAD), (x + 80, SY + Z_HEAD))
    vx = VTS[0][0]
    pipe("DN50", [(vx, z), (vx, SY + Z_VT)])
    a.rect("FP-HYDRANT", vx - 300, SY + Z_VT - 400, vx + 300, SY + Z_VT + 400)
    a.dim((vx - 300, SY), (vx, SY + Z_VT), (vx - 800, SY + Z_VT / 2), 90)
    a.text("TỦ VT1 - DN50", 5600, SY + Z_VT, 200)
    a.text("TRỤC CHÍNH DN100, TIM ỐNG +3,300", 15200, SY + 2850, 200)
    a.text("ĐẦU PHUN K=11.2 QUAY LÊN, CÁCH TRẦN 150", 15200, SY + 2450, 200)

    # ---- Tiêu đề, bảng khối lượng, chú thích, ghi chú
    a.text("MẶT BẰNG BỐ TRÍ SPRINKLER VÀ HỌNG NƯỚC VÁCH TƯỜNG", L / 2, B + 3300, 500)
    a.text("BẢN VẼ THỬ NGHIỆM - KHÔNG PHẢI THIẾT KẾ PCCC CHÍNH THỨC", L / 2, B + 2500)

    nx, q = L + 5000, quantities()
    rows = [("STT", "Vật tư", "Đơn vị", "SL"),
            ("1", "Đầu phun sprinkler K=11.2, quay lên", "cái", str(len(XS) * len(YS)))]
    rows += [(str(i + 2), f"Ống thép tráng kẽm {dn}", "m", f"{q[dn] / 1000:.1f}".replace(".", ","))
             for i, dn in enumerate(PIPE)]
    rows += [("6", "Tủ họng nước vách tường DN50", "bộ", str(len(VTS))),
             ("7", "Van khóa DN100", "cái", "1")]
    cols, rh, top = [0, 900, 7300, 8700, 10000], 500, B - 500
    a.text("BẢNG KHỐI LƯỢNG", nx, B, 350, AC_MIDDLE_LEFT)
    for i in range(len(rows) + 1):
        a.line("FP-TEXT", (nx, top - i * rh), (nx + cols[-1], top - i * rh))
    for cx in cols:
        a.line("FP-TEXT", (nx + cx, top), (nx + cx, top - len(rows) * rh))
    for i, row in enumerate(rows):
        for j, s in enumerate(row):
            yy = top - (i + 0.5) * rh
            if j == 1 and i:
                a.text(s, nx + cols[1] + 150, yy, 220, AC_MIDDLE_LEFT)
            else:
                a.text(s, nx + (cols[j] + cols[j + 1]) / 2, yy, 220)

    ly = 8600
    a.text("CHÚ THÍCH", nx, ly, 350, AC_MIDDLE_LEFT)
    items = [f"Ống {dn}" + (" (trục chính)" if dn == "DN100" else "") for dn in PIPE]
    items += ["Đầu phun sprinkler K=11.2", "Tủ họng nước vách tường DN50", "Van khóa DN100"]
    for i, s in enumerate(items):
        yy = ly - 700 - 550 * i
        if i < 4:
            pipe(list(PIPE)[i], [(nx, yy), (nx + 900, yy)])
        elif i == 4:
            head(nx + 450, yy)
        elif i == 5:
            cabinet(nx + 150, yy - 90, nx + 750, yy + 90)
        else:
            valve(nx + 450, yy)
        a.text(s, nx + 1200, yy, 220, AC_MIDDLE_LEFT)

    ny = 3300
    a.text("GHI CHÚ", nx, ny, 350, AC_MIDDLE_LEFT)
    for i, s in enumerate((
            "Đơn vị: mm; cao độ: m. Tường xây 110.",
            "Đầu phun cách nhau 3000 x 3000; cách tường 1000 và 1500.",
            "Ống nhánh: 1 đầu DN25, 2 đầu DN32, 3 đầu DN50.",
            "Toàn bộ ống là thép tráng kẽm.",
            "Tâm họng nước cao 1250 so với sàn.",
            "Mỗi điểm trong phòng cách cả 2 họng không quá 20 m.",
            "Khối lượng ống chưa kể phụ kiện và hao hụt.",
            "Cỡ ống chưa qua tính toán thủy lực.")):
        a.text(f"{i + 1}. {s}", nx, ny - 650 - 480 * i, 220, AC_MIDDLE_LEFT)


def verify_fp(doc):
    ents = [doc.ModelSpace.Item(i) for i in range(doc.ModelSpace.Count)]
    pipe_layers = [v[0] for v in PIPE.values()]
    dims = [1000, *[S] * 6, 1000, 1500, *[S] * 4, 1500, Z_VT]
    fails = room.verify(doc, dims, ("A-SYMB", "A-DOOR", "FP-SPRINKLER", "FP-HYDRANT", *pipe_layers))

    def check(name, ok, info=""):
        nonlocal fails
        fails += not ok
        print("[OK] " if ok else "[LỖI]", name, info)

    heads = [tuple(round(v) for v in e.InsertionPoint[:2]) for e in ents
             if e.ObjectName == "AcDbBlockReference" and e.Name == BLOCK and e.InsertionPoint[0] < L]
    check("35 đầu phun đúng lưới 3 x 3 m", sorted(heads) == sorted((x, y) for x in XS for y in YS), len(heads))
    # Ống trong mặt bằng, đọc ngược từ bản vẽ
    got = {}
    for e in ents:
        if e.ObjectName == "AcDbPolyline" and e.Layer in pipe_layers:
            c = [round(v) for v in e.Coordinates]
            if c[0] < L and min(c[1], c[3]) >= 0:
                got.setdefault(e.Layer, []).append(c)
    n_ok = 0
    for hx, hy in heads:              # số đầu phun từ đây ra xa trục -> cỡ ống phải tới đầu này
        far = sum(1 for x, y in heads if x == hx and (y - MAIN_Y) * (hy - MAIN_Y) > 0
                  and abs(y - MAIN_Y) >= abs(hy - MAIN_Y))
        end = hy - HEAD_R if hy > MAIN_Y else hy + HEAD_R
        n_ok += any(c[2] == hx and c[3] == end for c in got[PIPE[BY_HEADS[far]][0]])
    check("Mọi đầu phun nối ống đúng cỡ DN25/32/50", n_ok == len(heads), f"{n_ok}/{len(heads)}")
    check("Trục chính DN100 tới nhánh cuối", got["FP-MAIN"] == [[MAIN_X0, MAIN_Y, XS[-1], MAIN_Y]])
    vt = [c for c in got[PIPE["DN50"][0]] if c[0] not in XS]
    check("2 ống DN50 xuống họng nước", len(vt) == 2 and all(c[1] == MAIN_Y for c in vt))
    far = [max(math.dist((x, yw), p) for p in ((0, 0), (L, 0), (0, B), (L, B))) for x, yw, _ in VTS]
    check("Cả 2 họng phủ hết phòng, R = 20 m", max(far) <= HOSE_R, [round(f) for f in far])
    print("Khối lượng (m):", {k: v / 1000 for k, v in quantities().items()})
    return fails


def main():
    app = connect()
    doc = new_metric_doc(app) if "--new" in sys.argv else app.ActiveDocument
    if not is_blank(doc):
        raise SystemExit(f"DỪNG: '{doc.Name}' không phải bản vẽ trắng. Dùng --new.")
    doc.StartUndoMark()
    try:
        setup(doc)
        draw_fp(doc, room.draw(doc, cut=CUT, SY=SY, shift=SHIFT, plain=False))
    finally:
        doc.EndUndoMark()
    wait_ready(app, doc)
    zoom_all(app, doc)
    fails = verify_fp(doc)
    if not fails:
        i = 1
        while (p := OUT_DIR / f"Room_15x20_SPR_{i:02d}.dwg").exists():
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
