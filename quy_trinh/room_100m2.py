"""Mặt bằng cốt +0.000: nhà 1000 m² có phòng 100 m² trần thấp bên trong và tủ họng nước vách tường;
kèm phần phòng trên mặt cắt 1-1 và kiểm tra.

Dùng bởi draw_ring_1000m2.py, không chạy riêng. Tọa độ phòng u = x - X0, v = y - Y0.
"""
import math

from acad_com import pt
from geom import connected, on_run

W, H, WALL = 40000, 25000, 200                          # nhà
X0, Y0, A, B = 21000, 0, 10000, 10000                   # vị trí phòng trong nhà, kích thước lọt lòng
PART, CEIL = 100, 3000                                  # dày vách, cao độ trần
PIPE_Z, DROP_Z = 3300, 5300                             # ống trên trần; đoạn ngang từ mạch vòng ra tường
US = VS = [500, 3500, 6500, 9500]
MAIN_V, RISER_U, WALL_V = 5000, 4700, 150               # ống phân phối; ống đứng sát tường nhà
TEE = (X0 + RISER_U, Y0 + MAIN_V)                       # điểm lấy nước trên mạch vòng
HX, HY = 50000, -38500                                  # gốc mặt bằng +0.000 trên bản vẽ
PX, PY = HX + X0, HY + Y0
LEFT = HX - 2000                                        # bên phải mốc này là mặt bằng +0.000
BLOCK, PLAN_BLOCK, HOSE = "SPRINKLER_SEC_DOWN", "SPRINKLER_DOWN", "HOSE_CABINET"
DOWN_LAYER, HOSE_LAYER, REACH_LAYER = "FP-SPRINKLER-DOWN", "FP-HOSE", "FP-HOSE-R20"
# Cỡ ống tạm chọn theo số đầu phun phía sau: 2 -> DN25, 4 -> DN40, 8 -> DN50, 16 -> DN65
PIPE = {"DN40": ("FP-DN40", 110, 90), "DN50": ("FP-DN50", 150, 100), "DN65": ("FP-DN65", 11, 120)}
MAINS = [("DN50", RISER_U, 3500), ("DN40", 3500, 500), ("DN50", RISER_U, 6500), ("DN40", 6500, 9500)]
BRANCH = [(5000, 3500), (3500, 500), (5000, 6500), (6500, 9500)]
# Tủ họng nước: mỗi vị trí 2 tủ đơn cạnh nhau (tâm cách tâm 800)
REACH, PAIR = 20000, 800
SPOTS = [(10000, 0), (36500, 0), (10000, H), (30000, H)]


def plan(u, v):
    return PX + u, PY + v


def house(x, y):
    return HX + x, HY + y


def setup(doc):
    doc.Layers.Add("A-PART").color = 254
    for layer, color, _ in PIPE.values():
        doc.Layers.Add(layer).color = color
    doc.Layers.Add(DOWN_LAYER).color = 201
    doc.Layers.Add(HOSE_LAYER).color = 1
    doc.Linetypes.Load("DASHED", "acadiso.lin")
    reach = doc.Layers.Add(REACH_LAYER)
    reach.color, reach.Linetype = 8, "DASHED"

    blk = doc.Blocks.Add(pt(0, 0), BLOCK)               # mặt cắt: đầu phun quay xuống, gốc tại trục ống
    c = CEIL - PIPE_Z
    blk.AddLine(pt(0, 0), pt(0, c - 100))
    blk.AddLine(pt(-90, c - 100), pt(90, c - 100))
    blk.AddLine(pt(-90, c - 100), pt(0, c - 10))
    blk.AddLine(pt(90, c - 100), pt(0, c - 10))
    blk = doc.Blocks.Add(pt(0, 0), PLAN_BLOCK)          # mặt bằng: vòng tròn + tam giác đặc chỉ xuống
    blk.AddCircle(pt(0, 0), 170)
    blk.AddSolid(pt(-125, 85), pt(125, 85), pt(0, -150), pt(0, -150))
    blk = doc.Blocks.Add(pt(0, 0), HOSE)                # tủ 600 x 200, gốc ở giữa cạnh sát tường
    for a, b in (((-300, 0), (300, 0)), ((300, 0), (300, 200)), ((300, 200), (-300, 200)), ((-300, 200), (-300, 0))):
        blk.AddLine(pt(*a), pt(*b))
    blk.AddSolid(pt(-300, 0), pt(300, 0), pt(-300, 200), pt(-300, 200))


def partition(at):
    """Vách ngăn chữ U dựa vào tường nhà."""
    return [at(*p) for p in ((-PART, 0), (-PART, B + PART), (A + PART, B + PART), (A + PART, 0),
                             (A, 0), (A, B), (0, B), (0, 0))]


def arcs(cx, cy, step=0.25):
    """Các cung R = 20 m nằm trong nhà; ngắt trong phòng (bị vách che), qua kích thước và nhãn tủ."""
    out, start = [], None
    for i in range(int(360 / step) + 1):
        a = math.radians(i * step)
        x, y = cx + REACH * math.cos(a), cy + REACH * math.sin(a)
        ok = (0 < x < W and 0 < y < H and not (X0 - PART < x < X0 + A + 3900 and y < B + PART)
              and not any(abs(x - sx) < 2100 and abs(y - sy) < 1400 for sx, sy in SPOTS))
        if ok and start is None:
            start = a
        if not ok and start is not None:
            out.append((start, a - math.radians(step)))
            start = None
    return out


def draw(g, sec, ring_z, legend):
    """g: poly, text, dim, arrow, block, circle, arc của script chính."""
    # 1. Trên mặt bằng ống dưới mái: vị trí phòng và đường ống cấp ra tường rồi đi xuống
    g.poly("A-PART", partition(lambda u, v: (X0 + u, Y0 + v)), True)
    for i, s in enumerate(("PHÒNG 100 m²", "TRẦN +3.000", "(XEM MB +0.000)")):
        g.text(s, X0 + 1850, 2500 - 350 * i, 200)
    g.poly("FP-DN65", [TEE, (TEE[0], WALL_V)], width=100)
    g.circle("FP-DN65", TEE[0], WALL_V, 140)
    g.text("DN65 XUỐNG SÁT TƯỜNG", TEE[0] + 250, 2300, 200, rot=90)

    # 2. Mặt bằng +0.000
    cx = HX + W / 2
    g.text("MẶT BẰNG CỐT +0.000 - PHÒNG 100 m² TRONG NHÀ 1000 m²", cx, -7300, 800)
    g.text("16 ĐẦU PHUN QUAY XUỐNG DƯỚI TRẦN +3.000 - 8 TỦ HỌNG NƯỚC VÁCH TƯỜNG, R = 20 m", cx, -8600, 450)
    for t in (0, WALL):
        g.poly("A-WALL", [house(-t, -t), house(W + t, -t), house(W + t, H + t), house(-t, H + t)], True)
    g.text("NHÀ 1000 m²", *house(8000, 13000), 400)
    g.poly("A-PART", partition(plan), True)
    g.poly("FP-DN65", [plan(RISER_U, WALL_V), plan(RISER_U, MAIN_V)], width=PIPE["DN65"][2])
    g.circle("FP-DN65", *plan(RISER_U, WALL_V), 140)
    g.text("DN65 TỪ MẠCH VÒNG XUỐNG", *plan(RISER_U + 270, 2300), 200, rot=90)
    for dn, u0, u1 in MAINS:
        layer, _, w = PIPE[dn]
        g.poly(layer, [plan(u0, MAIN_V), plan(u1, MAIN_V)], width=w)
        g.text(dn, *plan((u0 + u1) / 2, MAIN_V + 270), 200)
    for u in US:
        for v0, v1 in BRANCH:
            g.poly("FP-DN25", [plan(u, v0), plan(u, v1)], width=50)
            g.text("DN25", *plan(u - 230, (v0 + v1) / 2), 200, rot=90)
    n = 0
    for v in reversed(VS):
        for u in US:
            n += 1
            g.block(PLAN_BLOCK, *plan(u, v), layer=DOWN_LAYER)
            g.text(f"TR-{n:02d}", *plan(u + (-620 if u == US[-1] else 620), v + 250), 200)
    g.text("PHÒNG 100 m²", *plan(5000, 8200), 200)
    g.text("TRẦN +3.000", *plan(5000, 7850), 200)

    # Tủ họng nước vách tường và bán kính phục vụ
    n = 0
    for x, y in SPOTS:
        up = y == 0
        for dx in (-PAIR / 2, PAIR / 2):
            g.block(HOSE, *house(x + dx, y), layer=HOSE_LAYER, rot=0 if up else 180)
        s = 1 if up else -1
        g.text(f"HN-{n + 1:02d}, HN-{n + 2:02d}", *house(x, y + s * 550), 300)
        g.text("2 TỦ ĐƠN, R = 20 m", *house(x, y + s * 1050), 300)
        n += 2
        for a0, a1 in arcs(x, y):
            g.arc(REACH_LAYER, *house(x, y), REACH, a0, a1)

    for v0, v1 in ((H + 350, H + 900), (-450, -1000)):
        g.poly("A-SECT", [plan(5000, v0), plan(5000, v1)], width=60)
        g.arrow(*plan(5000, v1), *plan(4100, v1))
        g.text("1", *plan(5350, (v0 + v1) / 2), 450)
    chain = (0, *US, A)
    for a, b in zip(chain, chain[1:]):
        s, tight = (a - 900 if a == 0 else b + 900), b - a < 1000
        g.dim(plan(a, -200), plan(b, -200), plan((a + b) / 2, -2700), 0, plan(s, -2290) if tight else None)
        g.dim(plan(A + PART, a), plan(A + PART, b), plan(A + 1900, (a + b) / 2), 90,
              plan(A + 1490, s) if tight else None)
    g.dim(plan(A + PART, 0), plan(A + PART, B), plan(A + 3300, B / 2), 90)
    chain = (0, SPOTS[0][0], X0, X0 + A, SPOTS[1][0], W)
    for a, b in zip(chain, chain[1:]):
        g.dim(house(a, -200), house(b, -200), house((a + b) / 2, -4200))
    g.dim(house(0, -200), house(W, -200), house(W / 2, -5700))
    chain = (0, SPOTS[2][0], SPOTS[3][0], W)
    for a, b in zip(chain, chain[1:]):
        g.dim(house(a, H + 200), house(b, H + 200), house((a + b) / 2, H + 1700))
    xr = W + WALL
    g.dim(house(xr, 0), house(xr, H), house(xr + 1800, H / 2), 90)

    # 3. Phần phòng trên mặt cắt 1-1 (trục ngang = y)
    g.poly("A-PART", [sec(B, 0), sec(B + PART, 0), sec(B + PART, CEIL), sec(B, CEIL)], True)
    g.poly("A-PART", [sec(0, CEIL), sec(B + PART, CEIL), sec(B + PART, CEIL + 50), sec(0, CEIL + 50)], True)
    for v0, v1 in BRANCH:
        g.poly("FP-DN25", [sec(v0, PIPE_Z), sec(v1, PIPE_Z)], width=50)
    # Từ mạch vòng: xuống, ngang ra sát tường, xuống theo tường, vào phòng trên trần
    g.poly("FP-DN65", [sec(MAIN_V, ring_z), sec(MAIN_V, DROP_Z), sec(WALL_V, DROP_Z),
                       sec(WALL_V, PIPE_Z), sec(MAIN_V, PIPE_Z)], width=80)
    g.circle("FP-DN50", *sec(MAIN_V, PIPE_Z), 90)
    g.text("DN65 RA SÁT TƯỜNG", *sec(2700, DROP_Z - 240), 200)
    g.text("DN65", *sec(WALL_V + 260, 4350), 200, rot=90)
    for s, v in (("DN65 (DN25 PHÍA SAU)", 2500), ("DN50", 5500), ("DN25", 8000)):
        g.text(s, *sec(v, PIPE_Z + 240), 200)
    for v in VS:
        g.block(BLOCK, *sec(v, PIPE_Z), layer=DOWN_LAYER)
    g.text("PHÒNG 100 m²", *sec(5000, 1700), 350)
    g.text("ĐẦU PHUN QUAY XUỐNG", *sec(5000, 1100), 300)
    g.dim(sec(B + PART, 0), sec(B + PART, CEIL), sec(B + 1500, CEIL / 2), 90)
    g.poly(HOSE_LAYER, [sec(H - 200, 950), sec(H, 950), sec(H, 1550), sec(H - 200, 1550)], True)
    g.text("TỦ HỌNG NƯỚC", *sec(H - 2150, 1450), 300)
    g.text("TÂM +1.250", *sec(H - 2150, 1000), 300)

    # 4. Chú thích
    lx, ly = legend
    g.text("MẶT BẰNG CỐT +0.000", lx, ly, 500, center=False)
    g.block(PLAN_BLOCK, lx + 800, ly - 1200, 2, layer=DOWN_LAYER)
    g.text("Đầu phun quay xuống, dưới trần (16 cái)", lx + 2200, ly - 1200, 450, center=False)
    size = {"DN65": ring_z - DROP_Z + (MAIN_V - WALL_V) * 2 + DROP_Z - PIPE_Z, "DN50": 0, "DN40": 0}
    for dn, a, b in MAINS:
        size[dn] += abs(a - b)
    rows = [(PIPE[dn][0], PIPE[dn][2], f"Ống {dn}, L = {n / 1000:.1f} m") for dn, n in size.items()]
    n = len(US) * sum(abs(a - b) for a, b in BRANCH)
    rows.append(("FP-DN25", 50, f"Ống nhánh DN25, L = {n / 1000:.1f} m"))
    rows.append((REACH_LAYER, 0, "Bán kính phục vụ của họng nước R = 20 m"))
    for i, (layer, w, s) in enumerate(rows):
        y = ly - 2400 - 1200 * i
        g.poly(layer, [(lx, y), (lx + 1600, y)], width=w)
        g.text(s, lx + 2200, y, 450, center=False)
    y = ly - 2400 - 1200 * len(rows)
    g.block(HOSE, lx + 800, y - 200, 2, layer=HOSE_LAYER)
    g.text("Tủ họng nước vách tường, tủ đơn (8 cái)", lx + 2200, y, 450, center=False)


def verify(check, room, heads, low, down, ring, feed, hoses):
    """room/low: (layer, điểm, khép kín) của mặt bằng +0.000 (tọa độ u,v) / phần phòng trên mặt cắt (y,z).
    feed: ống DN65 trên mặt bằng dưới mái. hoses: (x, y) tủ họng nước trong nhà."""
    def box(p):
        xs, ys = zip(*p)
        return tuple(round(c) for c in (min(xs), min(ys), max(xs), max(ys)))
    shell = [box(p) for l, p, c in room if l == "A-WALL" and c]
    check("MB +0.000: có đủ vòng bao nhà 40000 x 25000", (-X0, -Y0, W - X0, H - Y0) in shell)
    inner = [{(round(x), round(y)) for x, y in p} for l, p, c in room if l == "A-PART" and c]
    check("Phòng: lọt lòng 10000 x 10000 = 100 m², nằm trong nhà", len(inner) == 1
          and {(0, 0), (A, 0), (A, B), (0, B)} <= inner[0]
          and 0 <= X0 - PART and X0 + A + PART <= W and Y0 + B + PART <= H)
    near = {round(min(math.dist(a, b) for b in heads if b != a)) for a in heads}
    check("Phòng: 16 đầu phun, cách nhau 3000, trong phòng", len(set(heads)) == len(heads) == 16
          and near == {3000} and all(0 < u < A and 0 < v < B for u, v in heads), near)
    runs = [p for l, p, _ in room if l.startswith("FP-DN")]
    fed = connected((RISER_U, WALL_V), runs)
    check("Phòng: mọi đầu phun nối về ống đứng", len(fed) == len(runs)
          and all(any(math.dist(h, p[-1]) < 1 for p in runs) for h in heads), f"{len(runs)} đoạn ống")
    check("Ống cấp: lấy từ mạch vòng, ống đứng sát tường nhà", len(feed) == 1 and on_run(feed[0][0], ring)
          and feed[0][-1] == (X0 + RISER_U, Y0 + WALL_V) and feed[0][-1][1] <= 200)

    def beyond(p, dn):                                  # số đầu phun phía sau đoạn ống
        (u0, v0), (u1, v1) = p
        if dn == "FP-DN65":
            return len(heads)
        if dn == "FP-DN25":
            return sum(u == round(u1) and (v - MAIN_V) * (v1 - MAIN_V) > 0
                       and abs(v - MAIN_V) >= abs(v1 - MAIN_V) - 1 for u, v in heads)
        return sum((u - RISER_U) * (u1 - RISER_U) > 0 and abs(u - RISER_U) >= abs(u1 - RISER_U) - 1 for u, v in heads)
    limit = {"FP-DN25": 2, "FP-DN40": 4, "FP-DN50": 8, "FP-DN65": 16}
    check("Phòng: cỡ ống đúng theo số đầu phun", all(
        limit[l] / 2 <= beyond(p, l) <= limit[l] for l, p, _ in room if l.startswith("FP-DN")))
    boxes = [box(p) for l, p, c in low if l == "A-PART" and c]
    check("Mặt cắt: vách và trần phòng cao 3000", (B, 0, B + PART, 3000) in boxes
          and any(b[1] == 3000 and b[0] == 0 for b in boxes))
    check("Mặt cắt: đầu phun quay xuống khớp mặt bằng phòng",
          sorted(round(y) for y, _ in down) == sorted({v for _, v in heads})
          and all(abs(z - PIPE_Z) < 1 for _, z in down), len(down))

    pairs = [min(math.dist(a, b) for b in hoses if b != a) for a in hoses]
    check("Tủ họng nước: 8 tủ đơn, từng cặp cạnh nhau, sát tường, ngoài phòng", len(hoses) == 8
          and all(abs(d - PAIR) < 1 for d in pairs) and all(y in (0, H) for _, y in hoses)
          and not any(X0 - PART - 300 < x < X0 + A + PART + 300 and y == 0 for x, y in hoses))
    least = min(sum(math.dist((x, y), h) <= REACH for h in hoses)
                for x in range(0, W + 1, 500) for y in range(0, H + 1, 500))
    check("Tủ họng nước: mọi điểm trong nhà có ít nhất 2 họng trong R = 20 m (đường thẳng)", least >= 2, f"ít nhất {least}")
