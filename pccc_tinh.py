"""Tính bố trí PCCC (không phụ thuộc AutoCAD nên kiểm thử được riêng). Đơn vị: mm.

Mọi giới hạn mặc định lấy từ quy trình sẵn có (quy_trinh/office_config.py và các script vẽ);
đó là GIẢ ĐỊNH, kỹ sư phải đối chiếu tiêu chuẩn. Cỡ ống chọn theo số đầu phun, KHÔNG phải tính thủy lực.
"""
import math
from dataclasses import dataclass, field

from office_config import SP_MAX_AREA, SP_MAX_SPACING, SP_MAX_WALL

# Số đầu phun phía sau tối đa -> cỡ ống. Gộp từ draw_room_15x20_fp.BY_HEADS và room_100m2.PIPE
BANG_CO_ONG = [(1, "DN25"), (2, "DN32"), (8, "DN50"), (16, "DN65")]
CO_LON_NHAT = "DN100"
TUONG_TOI_THIEU = 300

# TCVN 7336:2021, Bảng 1 (trang 10 của PDF). Nhóm nguy cơ phát sinh cháy (Phụ lục A) ->
# (khoảng cách tối đa giữa các đầu phun mm, lưu lượng tối thiểu l/s, diện tích tính toán tối thiểu m²).
# Nhóm 4.2 chỉ có số liệu cho dung dịch tạo bọt; nhóm 5-7 lấy lưu lượng theo Bảng 2 nên để None.
NHOM_NGUY_CO = {"1": (4000, 10, 60), "2": (4000, 30, 120), "3": (4000, 60, 120), "4.1": (4000, 110, 180),
                "4.2": (3000, 65, 180), "5": (3000, None, 90), "6": (3000, None, 90), "7": (3000, None, 90)}
KC_TOI_THIEU = 1500                     # Điều 5.2.22: giữa các đầu phun, theo phương ngang
TUONG_K23 = 1200                        # Điều 5.2.22: tường, vách cấp nguy hiểm cháy K2, K3 và loại khác
DAU_MOI_CUM = 800                       # Điều 5.2.3
VAN_TOC_MAX = 10                        # m/s, Phụ lục B, B.1.9


class LoiDuLieu(ValueError):
    """Dữ liệu đầu vào không hợp lệ; thông báo được trả thẳng cho Claude."""


@dataclass
class Ong:
    dn: str
    vai_tro: str                    # "truc" | "nhanh" | "hong"
    diem: list


@dataclass
class BoTri:
    phong: tuple
    xs: list
    ys: list
    ong: list = field(default_factory=list)
    nguon: tuple = None             # điểm lấy nước
    canh_bao: list = field(default_factory=list)
    canh_bao_ong: list = field(default_factory=list)    # chỉ có nghĩa khi vẽ ống

    @property
    def dau(self):
        return [(x, y) for y in reversed(self.ys) for x in self.xs]


def co_ong(so_dau):
    return next((dn for n, dn in BANG_CO_ONG if so_dau <= n), CO_LON_NHAT)


def gioi_han(nhom, tuong_chay="K0-K1", max_kc=None, max_tuong=None):
    """(khoảng cách tối đa, cách tường tối đa, cảnh báo) theo nhóm nguy cơ cháy và cấp nguy hiểm cháy của tường."""
    if nhom not in NHOM_NGUY_CO:
        raise LoiDuLieu(f"Nhóm nguy cơ phát sinh cháy phải là một trong: {', '.join(NHOM_NGUY_CO)} (TCVN 7336:2021, Phụ lục A).")
    kc = NHOM_NGUY_CO[nhom][0]
    if max_kc and max_kc > kc:
        raise LoiDuLieu(f"max_khoang_cach {max_kc} mm vượt {kc} mm của nhóm {nhom} (TCVN 7336:2021, Bảng 1).")
    tuong, cb = (kc // 2 if tuong_chay == "K0-K1" else TUONG_K23), []
    if max_tuong and max_tuong > tuong:
        cb.append(f"max_cach_tuong {max_tuong} mm vượt {tuong} mm (TCVN 7336:2021, Điều 5.2.22): "
                  "chỉ dùng khi có tài liệu kỹ thuật của nhà sản xuất đầu phun.")
    return max_kc or kc, max_tuong or tuong, cb


def van_toc(dn, nhom, dien_tich):
    """Vận tốc nước (m/s) trong ống theo lưu lượng tối thiểu Bảng 1; phòng nhỏ hơn diện tích tính toán thì giảm theo tỉ lệ.
    None nếu Bảng 1 không cho lưu lượng. Lấy đường kính danh nghĩa, chỉ để sàng lọc."""
    _, q, s = NHOM_NGUY_CO[nhom]
    return None if q is None else q * min(1, dien_tich / s) / 1000 / (math.pi / 4 * (int(dn[2:]) / 1000) ** 2)


def kiem_truc(ong, so_dau, dien_tich, nhom=None):
    """Cảnh báo về cỡ trục chính."""
    so = lambda o: int(o.dn[2:])
    truc, nhanh = [o for o in ong if o.vai_tro == "truc"], [o for o in ong if o.vai_tro == "nhanh"]
    dau, cb = truc[0], []
    if nhanh and so(max(nhanh, key=so)) > so(dau):
        cb.append(f"Trục {dau.dn} nhỏ hơn nhánh {max(nhanh, key=so).dn}.")
    if so_dau > DAU_MOI_CUM:
        cb.append(f"{so_dau} đầu phun trên một trục, vượt {DAU_MOI_CUM} đầu mỗi cụm bảo vệ (TCVN 7336:2021, Điều 5.2.3).")
    if nhom:
        v = van_toc(dau.dn, nhom, dien_tich)
        if v is None:
            cb.append(f"Nhóm {nhom}: lưu lượng lấy theo Bảng 2, chưa kiểm được cỡ trục {dau.dn}; phải tính thủy lực.")
        elif v > VAN_TOC_MAX:
            cb.append(f"Trục {dau.dn}: vận tốc khoảng {v:.1f} m/s, vượt {VAN_TOC_MAX} m/s (TCVN 7336:2021, B.1.9).")
    return cb


def loc_phong(ds, sai=50):
    """Các chữ nhật [x0,y0,x1,y1] đọc từ một layer -> (phòng, [{"vung", "ly_do"}] đã bỏ).

    Bỏ hình trùng, hình quá nhỏ (cột), khung bao/mép ngoài tường (các hình bên trong lấp từ nửa diện tích trở lên).
    Chồng lấn không rõ đâu là phòng thì báo lỗi, không đoán.
    """
    dt = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    trong = lambda a, b: a[0] >= b[0] - sai and a[1] >= b[1] - sai and a[2] <= b[2] + sai and a[3] <= b[3] + sai
    bo, giu = [], []
    for r in ds:
        if min(r[2] - r[0], r[3] - r[1]) < 1000:
            bo.append({"vung": list(r), "ly_do": "cạnh dưới 1 m, coi là cột hoặc hộp kỹ thuật"})
        else:
            giu.append(r)
    giu.sort(key=lambda r: (r[0], -dt(r)))
    cham, trung = {i: [] for i in range(len(giu))}, set()       # cham[i]: các hình chồng lên i
    for i, a in enumerate(giu):
        for j in range(i + 1, len(giu)):
            b = giu[j]
            if b[0] >= a[2] - sai:
                break
            if i in trung or j in trung or min(a[3], b[3]) - max(a[1], b[1]) <= sai or min(a[2], b[2]) - max(a[0], b[0]) <= sai:
                continue
            if trong(a, b) and trong(b, a):
                trung.add(j)
                bo.append({"vung": list(b), "ly_do": "trùng một phòng khác"})
            else:
                cham[i].append(j), cham[j].append(i)
    khung = set()
    for i in sorted(set(cham) - trung, key=lambda i: -dt(giu[i])):
        con = [j for j in cham[i] if j not in trung and trong(giu[j], giu[i])]
        ngoai = [j for j in con if not any(k != j and k in con and trong(giu[j], giu[k]) for k in cham[j])]
        if con and sum(dt(giu[j]) for j in ngoai) >= .5 * dt(giu[i]):
            khung.add(i)
            bo.append({"vung": list(giu[i]), "ly_do": f"khung bao hoặc mép ngoài tường của {len(ngoai)} phòng"})
    con_lai = [i for i in cham if i not in trung | khung]
    roi = [(giu[i], giu[j]) for i in con_lai for j in cham[i] if i < j and j not in trung | khung]
    if roi:
        raise LoiDuLieu("Có hình chồng lên nhau, không rõ hình nào là phòng: "
                        + "; ".join(f"{list(a)} và {list(b)}" for a, b in roi[:4]) + (f" (và {len(roi) - 4} cặp nữa)" if len(roi) > 4 else "")
                        + ". Chưa vẽ gì; chuyển khung bao sang layer khác hoặc truyền phong.")
    return [giu[i] for i in con_lai], bo


def _chia_deu(a, b, n):
    s = (b - a) / n
    if n > 1 and s < KC_TOI_THIEU:              # phòng hẹp: giữ khoảng cách tối thiểu, đẩy hàng ngoài về phía tường
        le = ((b - a) - (n - 1) * KC_TOI_THIEU) / 2
        if le >= TUONG_TOI_THIEU:
            return [round(a + le + KC_TOI_THIEU * i) for i in range(n)]
    return [round(a + s * (i + .5)) for i in range(n)]


def _theo_buoc(a, b, buoc):
    """Hàng cách nhau đúng `buoc`, canh giữa, sát tường không quá nửa bước (như các script mẫu)."""
    n = max(1, math.ceil((b - a) / buoc - 1e-9))
    le = ((b - a) - (n - 1) * buoc) / 2
    if n > 1 and le < TUONG_TOI_THIEU:          # hàng ngoài dính tường -> chia đều lại
        return _chia_deu(a, b, n)
    return [round(a + le + buoc * i) for i in range(n)]


def luoi_dau_phun(phong, buoc=None, max_dt=SP_MAX_AREA, max_kc=SP_MAX_SPACING, max_tuong=SP_MAX_WALL):
    """Trả về (xs, ys, cảnh báo). Không có `buoc` -> lưới ít đầu phun nhất thỏa giới hạn."""
    x0, y0, x1, y1 = phong
    w, h = x1 - x0, y1 - y0
    if w < 2 * TUONG_TOI_THIEU or h < 2 * TUONG_TOI_THIEU:
        raise LoiDuLieu(f"Phòng quá nhỏ hoặc sai tọa độ: {w:.0f} x {h:.0f} mm (cần x1 > x0, y1 > y0).")
    if min(max_dt, max_kc, max_tuong) <= 0 or (buoc is not None and buoc < 500):
        raise LoiDuLieu("Giới hạn phải dương và bước lưới phải từ 500 mm trở lên.")
    if w * h / 1e6 / max_dt > 3000 or (buoc and w * h / buoc ** 2 > 3000):
        raise LoiDuLieu("Phòng cần hơn 3000 đầu phun; hãy chia thành nhiều khu vực.")
    if buoc:
        xs, ys = _theo_buoc(x0, x1, buoc), _theo_buoc(y0, y1, buoc)
    else:
        need = lambda n: max(1, math.ceil(max(n / max_kc, n / 2 / max_tuong) - 1e-9))
        best = None
        for nx in range(need(w), need(w) * 3 + 3):
            ny = max(need(h), math.ceil(w * h / 1e6 / max_dt / nx - 1e-9))
            chat = any(n > 1 and (d - 2 * TUONG_TOI_THIEU) / (n - 1) < KC_TOI_THIEU for d, n in ((w, nx), (h, ny)))
            key = (chat, nx * ny, abs(w / nx - h / ny))
            if best is None or key < best[0]:
                best = (key, nx, ny)
        xs, ys = _chia_deu(x0, x1, best[1]), _chia_deu(y0, y1, best[2])

    cb = []
    sx = xs[1] - xs[0] if len(xs) > 1 else w
    sy = ys[1] - ys[0] if len(ys) > 1 else h
    le = max(xs[0] - x0, x1 - xs[-1], ys[0] - y0, y1 - ys[-1])
    if len(xs) > 1 and sx > max_kc + 1 or len(ys) > 1 and sy > max_kc + 1:
        cb.append(f"Khoảng cách đầu phun {sx} x {sy} vượt {max_kc} mm.")
    if len(xs) > 1 and sx < KC_TOI_THIEU - 1 or len(ys) > 1 and sy < KC_TOI_THIEU - 1:
        cb.append(f"Khoảng cách đầu phun {sx} x {sy} nhỏ hơn {KC_TOI_THIEU} mm (TCVN 7336:2021, Điều 5.2.22).")
    if min(sx, w) * min(sy, h) / 1e6 > max_dt + .01:
        cb.append(f"Diện tích mỗi đầu {sx * sy / 1e6:.1f} m² vượt {max_dt:g} m².")
    if le > max_tuong + 1:
        cb.append(f"Đầu phun cách tường {le:.0f} mm, vượt {max_tuong} mm.")
    return xs, ys, cb


def bo_tri(phong, buoc=None, max_dt=SP_MAX_AREA, max_kc=SP_MAX_SPACING, max_tuong=SP_MAX_WALL,
           huong="ngang", nguon="dau", dn_truc=None, keo_dai=1000, nhom=None):
    """Đầu phun + trục chính + nhánh cho một phòng chữ nhật.

    huong: trục chính chạy "ngang" (theo X) hoặc "doc" (theo Y).
    nguon: nước vào từ "dau" (trái/dưới) hay "cuoi" (phải/trên).
    dn_truc: None -> DN100, riêng phòng một hàng đầu phun thì giảm dần theo số đầu; có ghi thì luôn theo.
    """
    xs, ys, cb = luoi_dau_phun(phong, buoc, max_dt, max_kc, max_tuong)
    x0, y0, x1, y1 = phong
    ngang = huong == "ngang"
    us, vs, u0, u1 = (xs, ys, x0, x1) if ngang else (ys, xs, y0, y1)
    if nguon == "cuoi":
        us, dau = us[::-1], u1 + keo_dai
    else:
        dau = u0 - keo_dai
    at = (lambda u, v: (u, v)) if ngang else (lambda u, v: (v, u))

    ong = []
    if len(vs) == 1:                                    # một hàng: trục đi thẳng qua các đầu phun
        a = dau
        for i, u in enumerate(us):
            ong.append(Ong(dn_truc or co_ong(len(us) - i), "truc", [at(a, vs[0]), at(u, vs[0])]))
            a = u
        v_truc = vs[0]
    else:
        k = len(vs) // 2
        v_truc = round((vs[k - 1] + vs[k]) / 2)         # trục nằm giữa 2 hàng đầu phun
        ong.append(Ong(dn_truc or "DN100", "truc", [at(dau, v_truc), at(us[-1], v_truc)]))
        for u in us:
            for day in (vs[k:], vs[:k][::-1]):
                a = v_truc
                for i, v in enumerate(day):
                    ong.append(Ong(co_ong(len(day) - i), "nhanh", [at(u, a), at(u, v)]))
                    a = v
    cb_ong = kiem_truc(ong, len(xs) * len(ys), (x1 - x0) * (y1 - y0) / 1e6, nhom)
    if len(vs) == 1 and dn_truc and int(dn_truc[2:]) < int(co_ong(len(us))[2:]):
        cb_ong.append(f"Trục {dn_truc} nhỏ hơn cỡ {co_ong(len(us))} chọn theo {len(us)} đầu phun.")
    return BoTri(tuple(phong), xs, ys, ong, at(dau, v_truc), cb, cb_ong)


def hong_nuoc(bt, so_tia=2, ban_kinh=20000, tranh=()):
    """Chọn vị trí họng nước trên tường dưới/trên sao cho mọi điểm có >= so_tia họng trong bán kính
    (đường thẳng, chưa xét vật cản). Trục chính phải chạy ngang.

    tranh: [(x_tu, x_den, "tren"|"duoi")] đoạn tường không đặt được (cửa...).
    Trả về ([(x, y tường)], số điểm lưới còn thiếu).
    """
    x0, y0, x1, y1 = bt.phong
    truc = [x for o in bt.ong if o.vai_tro == "truc" for x, _ in o.diem]
    lo, hi = max(x0 + 600, min(truc)), min(x1 - 600, max(truc))
    ung = []
    buoc = max(500, (hi - lo) / 60)
    n = int((hi - lo) / buoc) if hi > lo else 0
    # Ống xuống họng tránh ống nhánh và mã đầu phun (chữ bên phải; cột sát tường phải thì bên trái)
    cam = [(c - 1300, c + 450) if x1 - c < 1150 else (c - 450, c + 1300) for c in bt.xs]
    day = [round(lo + buoc * i) for i in range(n + 1)]
    thoang = [x for x in day if not any(a < x < b for a, b in cam)]
    for x in thoang or [x for x in day if all(abs(x - c) >= 400 for c in bt.xs)]:
        for y, ten in ((y1, "tren"), (y0, "duoi")):
            if not any(a <= x <= b and t == ten for a, b, t in tranh):
                ung.append((x, y))
    s = max(1000, max(x1 - x0, y1 - y0) / 30)
    nx, ny = math.ceil((x1 - x0) / s), math.ceil((y1 - y0) / s)
    luoi = [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny) for i in range(nx + 1) for j in range(ny + 1)]
    phu = {c: sum(1 << i for i, p in enumerate(luoi) if math.dist(c, p) <= ban_kinh) for c in ung}
    het = (1 << len(luoi)) - 1

    def con_thieu(chon):
        """m[j]: các điểm còn thiếu ít nhất j + 1 họng."""
        m = [het] * so_tia
        for c in chon:
            m = [(m[j] & ~phu[c]) | (m[j + 1] & phu[c] if j + 1 < so_tia else 0) for j in range(so_tia)]
        return m

    def tham_lam(dau):
        chon = [dau]
        while (m := con_thieu(chon))[0]:
            con = [c for c in ung if all(math.dist(c, d) >= 800 for d in chon)]     # 800: hai tủ cạnh nhau
            if not con:
                break
            c = max(con, key=lambda c: ((m[0] & phu[c]).bit_count(), min(math.dist(c, d) for d in chon)))
            if not m[0] & phu[c]:
                break
            chon.append(c)
        for c in list(chon):                            # bỏ họng thừa
            it = [d for d in chon if d != c]
            if it and con_thieu(it)[0].bit_count() <= con_thieu(chon)[0].bit_count():
                chon = it
        return chon, con_thieu(chon)[0].bit_count()

    if not ung:
        return [], len(luoi)
    # thử nhiều điểm xuất phát, lấy phương án phủ đủ với ít họng nhất
    chon, thieu = min((tham_lam(c) for c in ung[::max(1, len(ung) // 24)]), key=lambda r: (r[1], len(r[0])))
    return sorted(chon, key=lambda c: (c[1], c[0])), thieu


def so_vn(x, le=1):
    return f"{x:.{le}f}".replace(".", ",")
