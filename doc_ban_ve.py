"""Đọc ngược, thống kê và kiểm tra bản vẽ (không sửa gì)."""
import math
import re
import time
import unicodedata
from collections import Counter, defaultdict

import cad_an_toan as at
import geom
import office_config as oc
from pccc_tinh import KC_TOI_THIEU, SP_MAX_AREA, SP_MAX_SPACING, SP_MAX_WALL
from ve import LEGEND, doc_ong_dung

HAN = 60                                # giây tối đa cho một lần đọc
LOAI = ("LINE", "LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "TEXT", "MTEXT", "INSERT", "DIMENSION",
        "HATCH", "SPLINE", "ELLIPSE", "ATTDEF", "MULTILEADER", "LEADER", "SOLID", "VIEWPORT")
LOAI_ONG = "LINE,LWPOLYLINE,POLYLINE,ARC"
DON_VI = {1: ("inch", 1), 4: ("mm", 1), 5: ("cm", 10), 6: ("m", 1000)}
# block của các script sẵn có -> thiết bị chuẩn
BLOCK_CU = {"SPRINKLER_TEST": "PC_SPRINKLER", "SPRINKLER_DOWN": "PC_SPRINKLER", "HOSE_CABINET": "PC_HOSECAB"}


def don_vi(doc):
    """(tên, hệ số ra mm, cảnh báo)."""
    n = doc.GetVariable("INSUNITS")
    ten, k = DON_VI.get(n, ("không khai báo", 1))
    return ten, k, None if n in (4, 5, 6) else f"INSUNITS={n} ({ten}); tạm coi 1 đơn vị = 1 mm, hãy đối chiếu một kích thước thật."


def _ds(ss):
    s = at.DT(ss, "SelectionSet")
    return [at.DT(s.goi("Item", i).o) for i in range(s.Count)]


def _ten_block(e):
    try:
        return e.EffectiveName          # block động
    except AttributeError:
        return e.Name


def thiet_bi(ten):
    """(tên thiết bị, ĐVT, mã chuẩn) hoặc None nếu block chưa biết."""
    rieng = at.CAU_HINH["block_cong_ty"].get(ten.upper())
    ma = BLOCK_CU.get(ten.upper(), ten.upper())
    if rieng in oc.DEV:
        ma = rieng
    elif rieng:
        return rieng, "cái", None
    if ma in oc.DEV:
        return oc.DEV[ma][3], oc.DEV[ma][5], ma
    if "SPRINK" in ma or "DAUPHUN" in ma.replace(" ", "").replace("_", ""):
        return f"Đầu phun sprinkler ({ten})", "cái", "PC_SPRINKLER"
    return None


_PCCC = re.compile(r"^FP-|CHUACHAY|PCCC|SPRINK|HONGNUOC|VACHTUONG|DAUPHUN")
_HE_KHAC = re.compile(r" (GIO|DIEN|GAS|DUCT|HVAC|DHKK|CABLE|LANH|KHOI|TEXT|DIM|CHU|NOTE|TAG) "
                      r"|THOATNUOC|NUOCTHAI|NUOCMUA|CAPNUOC|SINHHOAT|DIEUHOA|NUOCNGUNG|THONGGIO|HUTKHOI|GHICHU")


def he_khac(ten):
    """Layer có vẻ thuộc hệ khác (gió, điện, cấp thoát nước...) hoặc là chữ, không phải ống chữa cháy."""
    s = unicodedata.normalize("NFD", ten.upper().replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    lien = re.sub(r"[^A-Z0-9]", "", s)
    if _PCCC.search(s) or _PCCC.search(lien):
        return False
    return bool(_HE_KHAC.search(f" {re.sub('[^A-Z]+', ' ', s)} ") or _HE_KHAC.search(lien))


def co_layer(ten, moi_he=False):
    """Tên layer -> nhãn cỡ ống, hoặc None nếu không phải layer ống."""
    if ten.upper() == LEGEND:
        return None
    m = re.search(r"(?:DN|D|PHI)[ _-]?(\d{2,3})(?!\d)", ten, re.I)
    ong = re.search(r"^FP-(MAIN|BRANCH|FEED|DRAIN|DN)|\bDN[ _-]?\d|(?<![^\W_])(ONG|ỐNG|PIPE)(?![^\W_])", ten, re.I)
    if not ong or not moi_he and he_khac(ten):
        return None
    return f"DN{int(m[1])}" if m else "chưa rõ DN"


# ------------------------------------------------------------------ đọc tổng quan
def tom_tat(doc, gioi_han=40):
    het = time.time() + HAN
    ten, k, cb = don_vi(doc)
    loai = {t: n for t in LOAI if (n := at.chon(doc, t).Count)}
    tong = doc.ModelSpace.Count
    layer, bo = [], 0
    for l in doc.Layers:
        if time.time() > het:
            bo += 1
            continue
        n = at.chon(doc, layer=l.Name).Count
        if n:
            layer.append((n, l.Name, l.color, "" if l.LayerOn and not l.Freeze else " (tắt)"))
    layer.sort(reverse=True)
    blk, du = Counter(), True
    for e in _ds(at.chon(doc, "INSERT")):
        if time.time() > het:
            du = False
            break
        blk[_ten_block(e)] += 1
    lo, hi = doc.GetVariable("EXTMIN"), doc.GetVariable("EXTMAX")
    kq = {"ten": doc.Name, "duong_dan": doc.FullName or "(chưa lưu)", "don_vi": ten, "so_doi_tuong": tong,
          "pham_vi": [round(c) for c in (*lo[:2], *hi[:2])] if tong and abs(lo[0]) < 1e19 else None,
          "theo_loai": loai,
          "layer": [f"{t}{x}: {n}, màu {c}" for n, t, c, x in layer[:gioi_han]],
          "block": dict(blk.most_common(gioi_han))}
    ghi = [cb] if cb else []
    if len(layer) > gioi_han or len(blk) > gioi_han:
        ghi.append(f"Còn {max(0, len(layer) - gioi_han)} layer và {max(0, len(blk) - gioi_han)} block chưa liệt kê.")
    if bo or not du:
        ghi.append("Bản vẽ lớn, hết thời gian đọc: số liệu layer/block CHƯA đầy đủ.")
    if ghi:
        kq["luu_y"] = ghi
    return kq


def doi_tuong(doc, loai, layer="", vung=None, gioi_han=100):
    """Danh sách gọn các đối tượng: chữ, block, đường, vùng kín."""
    vung = _chuan_vung(vung)
    dxf = {"chu": "TEXT,MTEXT", "block": "INSERT", "duong": LOAI_ONG + ",CIRCLE", "vung_kin": "LWPOLYLINE"}[loai]
    het, kq, tong, du = time.time() + HAN, [], 0, True
    for e in _ds(at.chon(doc, dxf, layer)):
        if time.time() > het:
            du = False
            break
        r = _mo_ta(e, loai)
        if not r or vung and not (vung[0] <= r["p"][0] <= vung[2] and vung[1] <= r["p"][1] <= vung[3]):
            continue
        tong += 1
        if len(kq) < gioi_han:
            kq.append(r)
    out = {"tong": tong, "ds": kq}
    if tong > len(kq):
        out["luu_y"] = f"Chỉ hiện {len(kq)}/{tong}. Thu hẹp bằng layer hoặc vung."
    if not du:
        out["luu_y"] = "Hết thời gian đọc, danh sách CHƯA đầy đủ. Thu hẹp bằng layer."
    return out


def _mo_ta(e, loai):
    r2 = lambda p: [round(c) for c in p[:2]]
    if loai == "chu":
        return {"p": r2(e.InsertionPoint), "s": e.TextString[:200], "l": e.Layer}
    if loai == "block":
        return {"p": r2(e.InsertionPoint), "ten": _ten_block(e), "l": e.Layer, "goc": round(math.degrees(e.Rotation))}
    kieu = e.ObjectName
    if loai == "vung_kin":
        if not e.Closed:
            return None
        c = e.Coordinates
        lo = (min(c[::2]), min(c[1::2])), (max(c[::2]), max(c[1::2]))
        return {"p": r2(lo[0]), "p2": r2(lo[1]), "dinh": len(c) // 2, "dt": round(e.Area), "l": e.Layer}
    if kieu == "AcDbCircle":
        return {"p": r2(e.Center), "r": round(e.Radius), "l": e.Layer}
    d = _diem(e)
    return {"p": r2(d[0]), "p2": r2(d[-1]), "dinh": len(d), "dai": round(_dai(e)), "l": e.Layer}


def _diem(e):
    kieu = e.ObjectName
    if kieu in ("AcDbLine", "AcDbArc"):
        return [e.StartPoint[:2], e.EndPoint[:2]]
    c, b = e.Coordinates, 2 if kieu == "AcDbPolyline" else 3
    d = [tuple(c[i:i + 2]) for i in range(0, len(c), b)]
    return d + d[:1] if e.Closed else d


def _dai(e):
    return e.ArcLength if e.ObjectName == "AcDbArc" else e.Length


# ------------------------------------------------------------------ thống kê
def _chuan_vung(v):
    """Hai góc theo thứ tự nào cũng được."""
    return (min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])) if v else None


def cat_vung(d, vung):
    """Phần của đường gấp khúc d nằm trong vùng -> [các đường con]."""
    ra = []
    for a, b in geom.segs(d):
        t0, t1 = 0.0, 1.0
        for i in (0, 1):
            dx, lo, hi = b[i] - a[i], vung[i] - a[i], vung[i + 2] - a[i]
            if abs(dx) < 1e-9:
                if lo > 1e-6 or hi < -1e-6:
                    t0, t1 = 1, 0
            else:
                u, w = sorted((lo / dx, hi / dx))
                t0, t1 = max(t0, u), min(t1, w)
        if t1 - t0 < 1e-9:
            continue
        p, q = (tuple(a[i] + t * (b[i] - a[i]) for i in (0, 1)) if 0 < t < 1 else (a, b)[t >= 1] for t in (t0, t1))
        if ra and math.dist(ra[-1][-1], p) < 1e-6:
            ra[-1].append(q)
        else:
            ra.append([p, q])
    return ra


class MangOng:
    """Chỉ mục ô lưới cho mạng ống: cùng kết quả với geom.on_run/connected/nodes nhưng không phải so từng cặp."""

    def __init__(self, tuyen):
        self.tuyen = tuyen
        x, y = [p[0] for r in tuyen for p in r] or [0], [p[1] for r in tuyen for p in r] or [0]
        self.o, self.luoi = max(2000, (max(x) - min(x)) / 500, (max(y) - min(y)) / 500), defaultdict(list)
        s, t = self.o, geom.TOL * 2
        for i, r in enumerate(tuyen):
            for a, b in geom.segs(r):
                (xa, ya), (xb, yb) = sorted((a, b))
                for cx in range(math.floor((xa - t) / s), math.floor((xb + t) / s) + 1):
                    if xb - xa < 1e-9:
                        lo, hi = min(ya, yb), max(ya, yb)
                    else:
                        lo, hi = sorted(ya + (yb - ya) * max(0, min(1, (c - xa) / (xb - xa))) for c in (cx * s - t, cx * s + s + t))
                    for cy in range(math.floor((lo - t) / s), math.floor((hi + t) / s) + 1):
                        self.luoi[cx, cy].append((i, a, b))

    def doan(self, p):
        return [d for d in self.luoi.get((math.floor(p[0] / self.o), math.floor(p[1] / self.o)), ()) if geom.dist_seg(p, d[1], d[2]) <= geom.TOL]

    def tren(self, p):
        return {i for i, _, _ in self.doan(p)}

    def nhom(self):
        """Số hiệu mạng của từng tuyến; hai tuyến nối nhau thì cùng số."""
        cha = list(range(len(self.tuyen)))

        def goc(i):
            while cha[i] != i:
                cha[i] = cha[cha[i]]
                i = cha[i]
            return i
        for i, r in enumerate(self.tuyen):
            for p in r:
                for j in self.tren(p):
                    cha[goc(j)] = goc(i)
        return [goc(i) for i in range(len(cha))]

    def nut(self):
        kq = {}
        for p in {(round(x), round(y)) for r in self.tuyen for x, y in r}:
            kq[p] = {round(math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))) % 360
                     for _, a, b in self.doan(p) for q in (a, b) if math.dist(p, q) > geom.TOL}
        return kq


def _trong(p, vung):
    return not vung or vung[0] <= p[0] <= vung[2] and vung[1] <= p[1] <= vung[3]


def doc_ong(doc, layer_them=None, vung=None):
    """[(cỡ, layer, điểm, chiều dài)] của mọi ống. layer_them: {tên layer: nhãn} cho bản vẽ đặt tên khác.
    Có vung thì ống cắt qua biên được chia, chỉ lấy phần bên trong (đoạn cong tính theo tỉ lệ dây cung)."""
    them = {k.upper(): v for k, v in (layer_them or {}).items()}
    out = []
    for l in [l.Name for l in doc.Layers]:
        co = them.get(l.upper()) or co_layer(l)
        if not co:
            continue
        for e in _ds(at.chon(doc, LOAI_ONG, l)):
            d = [(p[0], p[1]) for p in _diem(e)]
            if not vung or all(_trong(p, vung) for p in d):
                out.append((co, l, d, _dai(e)))
                continue
            cd = lambda r: sum(math.dist(a, b) for a, b in geom.segs(r))
            tong = cd(d)
            for r in cat_vung(d, vung):
                out.append((co, l, r, _dai(e) * cd(r) / tong))
    return out


def thong_ke(doc, layer_ong=None, vung=None):
    vung = _chuan_vung(vung)
    ten, k, cb = don_vi(doc)
    ghi = [cb] if cb else []
    dem, khac = defaultdict(int), Counter()
    for e in _ds(at.chon(doc, "INSERT")):
        if e.Layer.upper() == LEGEND or not _trong(e.InsertionPoint, vung):
            continue
        n = _ten_block(e)
        tb = thiet_bi(n)
        if tb:
            dem[tb[:2]] += 1
        elif not n.startswith("*"):
            khac[n] += 1
    ong = doc_ong(doc, layer_ong, vung)
    dai = defaultdict(float)
    for co, _, _, d in ong:
        dai[co] += d * k / 1000
    dung = {} if vung else doc_ong_dung(doc)
    thu_tu = lambda s: (int(re.sub(r"\D", "", s) or 999), s)
    kq = {"ban_ve": doc.Name, "thiet_bi": [{"ten": t, "dvt": d, "so_luong": n} for (t, d), n in dem.items()],
          "ong": [{"co": c, "mat_bang_m": round(dai.get(c, 0), 2), "dung_m": round(dung.get(c, 0), 2),
                   "tong_m": round(dai.get(c, 0) + dung.get(c, 0), 2)} for c in sorted({*dai, *dung}, key=thu_tu)]}
    them = {t.upper() for t in layer_ong or {}}
    bo = [l.Name for l in doc.Layers if l.Name.upper() not in them and not co_layer(l.Name) and co_layer(l.Name, True)]
    bo = [t for t in bo if at.chon(doc, LOAI_ONG, t).Count]
    if bo:
        kq["layer_ong_bo_qua"] = bo[:25]
        ghi.append("layer_ong_bo_qua: tên giống ống của hệ khác nên KHÔNG tính; nếu là ống chữa cháy thì gán cỡ bằng layer_ong.")
    if khac:
        kq["block_chua_nhan_dien"] = dict(khac.most_common(25))
        ghi.append("Block chưa nhận diện KHÔNG tính vào vật tư; khai báo tên trong 'block_cong_ty' của cau_hinh.json.")
    if ong:
        nut = MangOng([[(x * k, y * k) for x, y in p] for _, _, p, _ in ong]).nut()
        pk = Counter({"PC_TEE": "Tê", "PC_ELBOW": "Co", "CROSS": "Tứ thông"}.get(geom.fitting(d)) for d in nut.values())
        kq["phu_kien_uoc_tinh"] = {t: n for t, n in pk.items() if t}
    if any(o["co"] == "chưa rõ DN" for o in kq["ong"]):
        ghi.append("Có ống trên layer không ghi DN; dùng tham số layer_ong để gán cỡ.")
    if vung and ong:
        ghi.append("Ống cắt qua biên vùng: chỉ tính phần nằm trong vùng.")
    if not dung and ong:
        ghi.append("Chiều dài đo trên mặt bằng, chưa gồm đoạn đứng.")
    ghi.append("Chưa gồm hao hụt; phụ kiện là ước tính theo nút ống.")
    kq["luu_y"] = ghi
    return kq


# ------------------------------------------------------------------ kiểm tra
def doc_kiem(doc, layer_ong=None, xet_chu=True):
    """Đọc một lần mọi thứ cần cho kiem_tra; dùng lại được khi kiểm nhiều phòng của cùng bản vẽ."""
    het = time.time() + HAN
    _, k, cb = don_vi(doc)
    dau, sy, chu = [], [], []
    for e in _ds(at.chon(doc, "INSERT")):
        if e.Layer.upper() == LEGEND:
            continue
        tb = thiet_bi(_ten_block(e))
        if tb and tb[2] == "PC_SPRINKLER":
            dau.append(tuple(e.InsertionPoint[:2]))
        if tb and xet_chu:
            sy.append((_ten_block(e), e.hop()))
    ong = doc_ong(doc, layer_ong)
    mang = MangOng([[(x * k, y * k) for x, y in p] for _, _, p, _ in ong])
    tong = 0
    if xet_chu:
        ds = _ds(at.chon(doc, "TEXT"))
        tong = len(ds)
        for e in ds:
            if time.time() > het:
                break
            chu.append((e.TextString, e.hop()))
    return {"k": k, "cb": cb, "dau": dau, "sy": sy, "ong": ong, "mang": mang, "nhom": mang.nhom(), "chu": chu, "tong_chu": tong}


def chong_chu(chu, khac):
    """Các cặp chữ đè chữ hoặc đè hình khác; quét theo trục x nên bản vẽ nhiều chữ vẫn nhanh."""
    ds = sorted([(r[0], r, t, True) for t, r in chu] + [(r[0], r, t, False) for t, r in khac], key=lambda d: d[0])
    ra = []
    for i, (_, r, t, la_chu) in enumerate(ds):
        for j in range(i + 1, len(ds)):
            x, r2, t2, la_chu2 = ds[j]
            if x >= r[2]:
                break
            if (la_chu or la_chu2) and geom.hit(r, r2):
                ra.append((t, t2) if la_chu else (t2, t))
    return ra


def kiem_tra(doc, vung=None, max_kc=SP_MAX_SPACING, max_tuong=SP_MAX_WALL, max_dt=SP_MAX_AREA, layer_ong=None,
             xet_chu=True, xet_ong=True, thieu_nhom=False, dl=None):
    """Đối chiếu bản vẽ thật với giới hạn. vung = mép trong của MỘT phòng chữ nhật (tùy chọn). dl: kết quả doc_kiem dùng lại."""
    muc, vung = [], _chuan_vung(vung)

    def ghi(ten, ok, tt=""):
        muc.append({"muc": ten, "dat": bool(ok), **({"chi_tiet": tt} if tt != "" else {})})

    dl = dl or doc_kiem(doc, layer_ong, xet_chu)
    k, cb, ong, mang = dl["k"], dl["cb"], dl["ong"], dl["mang"]
    ghi("Đơn vị mm", not cb and k == 1, cb or "")
    dau = [tuple(round(c * k) for c in p) for p in dl["dau"] if _trong(p, vung)]
    ghi("Có đầu phun, không trùng vị trí", dau and len(set(dau)) == len(dau), f"{len(dau)} đầu")
    if len(set(dau)) > 1:
        gan = [min(math.dist(a, b) for b in dau if b != a) for a in dau]
        ghi(f"Khoảng cách tới đầu gần nhất ≤ {max_kc}", max(gan) <= max_kc + 1, f"{min(gan):.0f}–{max(gan):.0f}")
        ghi(f"Khoảng cách tối thiểu ≥ {KC_TOI_THIEU} (TCVN 7336:2021, 5.2.22)", min(gan) >= KC_TOI_THIEU - 1,
            f"gần nhất {min(gan):.0f}" + ("" if vung or min(gan) >= KC_TOI_THIEU - 1 else "; hai đầu ở hai phòng khác nhau thì xét riêng từng phòng bằng vung"))
    if dau and thieu_nhom:
        ghi("Đã khai nhóm nguy cơ cháy", False, "chưa có nhom_nguy_co nên đang dùng giới hạn rộng nhất; hỏi kỹ sư rồi kiểm tra lại")
    if vung and dau:
        x0, y0, x1, y1 = (c * k for c in vung)
        xs, ys = sorted({p[0] for p in dau}), sorted({p[1] for p in dau})
        le = max(xs[0] - x0, x1 - xs[-1], ys[0] - y0, y1 - ys[-1])
        ghi(f"Cách tường ≤ {max_tuong}", le <= max_tuong + 1, f"xa nhất {le:.0f}")
        if len(xs) * len(ys) == len(set(dau)):          # lưới đều: xét riêng từng phương
            buoc = [b - a for d in (xs, ys) for a, b in zip(d, d[1:])]
            if buoc:
                ghi(f"Bước lưới mỗi phương ≤ {max_kc}", max(buoc) <= max_kc + 1, f"lớn nhất {max(buoc)}")
        ghi(f"Diện tích trung bình ≤ {max_dt:g} m²/đầu", (x1 - x0) * (y1 - y0) / 1e6 / len(dau) <= max_dt + .01,
            f"{(x1 - x0) * (y1 - y0) / 1e6 / len(dau):.2f}")
        n = max(2, min(40, int(max(x1 - x0, y1 - y0) / 500)))
        xa = max(min(math.dist((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * j / n), d) for d in dau)
                 for i in range(n + 1) for j in range(n + 1))
        ghi("Không có vùng hở", xa <= math.hypot(max_kc, max_kc) / 2 + 1, f"điểm xa đầu phun nhất {xa:.0f}")
    if not xet_ong:
        pass
    elif ong and dau:
        tren = {d: mang.tren(d) for d in set(dau)}
        ho = [d for d in dau if not tren[d]]
        ghi("Mọi đầu phun nằm trên ống", not ho, ho[:5] or "")
        so = len({dl["nhom"][i] for t in tren.values() for i in t})     # số mạng ống tách rời có đầu phun
        ghi("Ống liền một mạng", so <= 1, f"{so} mạng" + (" (nhiều phòng có nguồn riêng thì bình thường)" if so > 1 else ""))
    else:
        ghi("Có ống nối đầu phun", not dau, "không thấy ống")
    if xet_chu:
        khac = dl["sy"] + [(l, (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
                           for _, l, p, _ in ong for a, b in geom.segs(p) if a[0] == b[0] or a[1] == b[1]]
        dung = chong_chu(dl["chu"], khac)
        ghi("Chữ không chồng lấn", not dung, [f"{a} / {b}" for a, b in dung[:6]] or "")
        if len(dl["chu"]) < dl["tong_chu"]:
            ghi("Đã xét hết chữ", False, f"hết thời gian, mới xét {len(dl['chu'])}/{dl['tong_chu']} chữ")
    return {"ket_qua": "ĐẠT" if all(m["dat"] for m in muc) else f"{sum(not m['dat'] for m in muc)} mục KHÔNG ĐẠT",
            "muc": muc}


def rut_gon(kt):
    """Chỉ giữ mục không đạt để tiết kiệm token."""
    r = {"ket_qua": kt["ket_qua"], "so_muc": len(kt["muc"])}
    if loi := [m for m in kt["muc"] if not m["dat"]]:
        r["khong_dat"] = loi
    return r
