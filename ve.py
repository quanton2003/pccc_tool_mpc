"""Hàm vẽ dùng chung và các tác vụ vẽ cấp nghiệp vụ. Chỉ gọi với bản làm việc (cad_an_toan.tim_de_ghi)."""
import contextlib
import json
import math
import re

import cad_an_toan as at
import office_config as oc
import pccc_tinh as tinh
from acad_com import pt, pts2d, retry
from pccc_tinh import LoiDuLieu, so_vn

CHU, STYLE = "FP-TEXT", "VN_ARIAL"
LEGEND = "FP-LEGEND"                    # chú thích, bảng: không tính vào khối lượng
DN_HOP_LE = {f"DN{n}" for n in (15, 20, 25, 32, 40, 50, 65, 80, 100, 125, 150, 200, 250, 300)}
# màu, bề rộng nét ống: từ PIPE trong draw_room_15x20_fp.py / room_100m2.py
ONG = {"DN25": (30, 35), "DN32": (150, 50), "DN40": (110, 60), "DN50": (210, 70), "DN65": (11, 90),
       "DN80": (40, 100), "DN100": (1, 114)}
LAYERS = {**{k: v[:3] for k, v in oc.LAYERS.items()},
          "FP-SPRINKLER": (4, 30, "Continuous"), "FP-HYDRANT": (1, 35, "Continuous"),
          "FP-DIM": (3, 18, "Continuous"), "FP-TEXT": (2, 25, "Continuous"),
          LEGEND: (7, 18, "Continuous"), "A-SYMB": (6, 35, "Continuous")}


def layer_ong(dn, truc=False):
    return f"FP-MAIN-{dn}" if truc else f"FP-{dn}"


def kiem_dn(dn):
    dn = dn.upper().replace(" ", "")
    if dn not in DN_HOP_LE:
        raise LoiDuLieu(f"Đường kính '{dn}' không hợp lệ. Dùng: {', '.join(sorted(DN_HOP_LE, key=lambda s: int(s[2:])))}")
    return dn


def kiem_ten(ten, loai="layer"):
    if not ten or len(ten) > 100 or re.search(r'[<>/\\":;?*|,=`\x00-\x1f]', ten):
        raise LoiDuLieu(f"Tên {loai} không hợp lệ: {ten!r}")
    return ten


class BangVe:
    """Vẽ vào ModelSpace, nhớ mọi đối tượng đã tạo để hoàn tác khi lỗi giữa chừng."""

    def __init__(self, doc, ty_le=100):
        self.doc, self._ms, self.k = doc, at.DT(doc.ModelSpace, "ModelSpace"), ty_le / 100
        self.ty_le, self.tao = ty_le, []
        self._layer = {l.Name.upper() for l in doc.Layers}
        self._block = {b.Name.upper() for b in doc.Blocks}
        self._style = self._dim = None

    # ---- kiểu
    def layer(self, ten, mau=None, net=None, kieu=None):
        moi = ten.upper() not in self._layer
        if moi:
            kiem_ten(ten)
            m = re.fullmatch(r"FP-(?:MAIN-)?(DN\d+)", ten)
            sm, sn, sk = LAYERS.get(ten) or ((ONG.get(m[1], (6,))[0], 50, "Continuous") if m else (7, 25, "Continuous"))
            mau, net, kieu = mau if mau is not None else sm, net if net is not None else sn, kieu or sk
        lay = retry(lambda: self.doc.Layers.Add(ten))
        if mau is not None:
            lay.color = mau
        if net is not None:
            lay.Lineweight = net
        if kieu and kieu.lower() != "continuous":
            if kieu.upper() not in {t.Name.upper() for t in self.doc.Linetypes}:
                self.doc.Linetypes.Load(kieu, "acadiso.lin")
            lay.Linetype = kieu
        self._layer.add(ten.upper())
        return ten

    def style(self):
        if not self._style:
            if STYLE not in {s.Name for s in self.doc.TextStyles}:
                self.doc.TextStyles.Add(STYLE).SetFont("Arial", False, False, 0, 34)
            self._style = STYLE
        return STYLE

    def dimstyle(self):
        """Tạo dimstyle riêng; trả lại nguyên các biến DIM* và dimstyle đang dùng của bản vẽ."""
        if self._dim:
            return self._dim
        ten = f"PCCC_{self.ty_le:g}"
        if ten not in {d.Name for d in self.doc.DimStyles}:
            self.style()
            cu = self.doc.ActiveDimStyle
            for bien, gt in {"DIMSCALE": float(self.ty_le), "DIMTXT": 2.5, "DIMASZ": 2.0, "DIMEXO": 1.0,
                             "DIMEXE": 1.25, "DIMGAP": 0.8, "DIMDEC": 0, "DIMTAD": 1, "DIMTIH": 0,
                             "DIMTOH": 0, "DIMLFAC": 1.0, "DIMTXSTY": STYLE}.items():
                self.doc.SetVariable(bien, gt)
            self.doc.DimStyles.Add(ten).CopyFrom(self.doc)
            self.doc.ActiveDimStyle = cu
        self._dim = ten
        return ten

    def khoi(self, ten):
        """Bảo đảm block tồn tại: có sẵn trong bản vẽ, thiết bị trong thư viện, hoặc file block công ty."""
        if ten.upper() in self._block:
            return ten
        if ten in oc.DEV:
            _ve_ky_hieu(self.doc, ten)
        else:
            kiem_ten(ten, "block")
            tm = at.CAU_HINH["thu_muc_block"]
            f = tm / f"{ten}.dwg" if tm else None
            if not f or f.resolve().parent != tm or not f.is_file():
                raise LoiDuLieu(f"Không có block '{ten}'. Thiết bị sẵn có: {', '.join(oc.DEV)}")
            return str(f)                       # InsertBlock nhận đường dẫn, sau đó block nằm trong bản vẽ
        self._block.add(ten.upper())
        return ten

    # ---- đối tượng
    def _them(self, layer, ham, *a):
        if layer.upper() not in self._layer:
            self.layer(layer)
        e = self._ms.goi(ham, *a)
        self.tao.append(e)
        e.Layer = layer
        return e

    def poly(self, layer, diem, kin=False, rong=0):
        e = self._them(layer, "AddLightWeightPolyline", pts2d(diem))
        if kin:
            e.Closed = True
        if rong:
            e.ConstantWidth = rong
        return e

    def rect(self, layer, x0, y0, x1, y1):
        return self.poly(layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], True)

    def line(self, layer, a, b):
        return self._them(layer, "AddLine", pt(*a), pt(*b))

    def circle(self, layer, c, r):
        return self._them(layer, "AddCircle", pt(*c), r)

    def arc(self, layer, c, r, goc, goc2):
        return self._them(layer, "AddArc", pt(*c), r, math.radians(goc), math.radians(goc2))

    def text(self, s, x, y, cao=200, giua=True, goc=0, layer=CHU):
        e = self._them(layer, "AddText", s, pt(x, y), cao)
        e.StyleName = self.style()
        e.Alignment = 10 if giua else 9
        e.TextAlignmentPoint = pt(x, y)
        if goc:
            e.Rotation = math.radians(goc)
        return e

    def block(self, ten, x, y, layer=None, ti_le=1, goc=0):
        layer = layer or (oc.DEV[ten][0] if ten in oc.DEV else "0")
        nguon = self.khoi(ten)
        e = self._them(layer, "InsertBlock", pt(x, y), nguon, ti_le, ti_le, ti_le, math.radians(goc))
        self._block.add(ten.upper())
        return e

    def dim(self, p1, p2, vi_tri, goc=0, chu_tai=None):
        ds = self.dimstyle()
        e = self._them("FP-DIM", "AddDimRotated", pt(*p1), pt(*p2), pt(*vi_tri), math.radians(goc))
        e.StyleName = ds
        if chu_tai:
            e.TextMovement = 2                  # acDimTextMoveNoLeader
            e.TextPosition = pt(*chu_tai)
        return e

    def ong(self, dn, diem, truc=False, layer=None):
        return self.poly(layer or layer_ong(dn, truc), diem, rong=ONG.get(dn, (0, 120))[1])

    def hoan_tac(self):
        for e in reversed(self.tao):
            with contextlib.suppress(Exception):
                e.goi("Delete")
        self.tao.clear()


@contextlib.contextmanager
def giao_dich(doc, ty_le=100):
    """Một lần gọi = một bước Undo; lỗi giữa chừng thì xóa những gì vừa vẽ."""
    v = BangVe(doc, ty_le)
    retry(lambda: doc.StartUndoMark())
    try:
        yield v
    except BaseException:
        v.hoan_tac()
        raise
    finally:
        retry(lambda: doc.EndUndoMark())
    at.wait_ready(doc.Application, doc)


def _ve_ky_hieu(doc, ten):
    """Ký hiệu đơn giản theo kích thước trong office_config.DEV, vẽ trên layer 0."""
    tien_to, (a, b) = oc.DEV[ten][1], oc.DEV[ten][4]
    blk = doc.Blocks.Add(pt(0, 0), ten)
    duong = lambda p, q: blk.AddLine(pt(*p), pt(*q))
    if ten == "PC_SPRINKLER":
        blk.AddCircle(pt(0, 0), a)
        duong((-a, 0), (a, 0)), duong((0, -a), (0, a))
    elif ten in ("PC_GATE", "PC_DRAIN"):
        for p, q in (((-a, -b), (-a, b)), ((-a, b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, -b))):
            duong(p, q)
    else:
        if a == b:
            blk.AddCircle(pt(0, 0), a)
        else:
            for p, q in (((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b))):
                duong(p, q)
        if ten == "PC_HOSECAB":
            duong((-a, -b), (a, b)), duong((-a, b), (a, -b))
        elif ten not in ("PC_TEE", "PC_ELBOW"):
            if STYLE not in {s.Name for s in doc.TextStyles}:
                doc.TextStyles.Add(STYLE).SetFont("Arial", False, False, 0, 34)
            t = blk.AddText(tien_to, pt(0, 0), min(a, b))
            t.StyleName, t.Layer = STYLE, "0"
            t.Alignment = 10
            t.TextAlignmentPoint = pt(0, 0)


# ------------------------------------------------------------------ đoạn ống đứng (không đo được trên mặt bằng)
_DAU_DUNG = re.compile(r"PCCC_ONG_DUNG=(\{.*?\})")


def doc_ong_dung(doc):
    m = _DAU_DUNG.search(doc.SummaryInfo.Keywords or "")
    try:
        return {k: float(v) for k, v in json.loads(m[1]).items()} if m else {}
    except ValueError:
        return {}


def ghi_ong_dung(doc, them):
    """Cộng dồn chiều dài ống đứng (m) vào thuộc tính Keywords của bản làm việc."""
    d = doc_ong_dung(doc)
    for k, v in them.items():
        d[k] = round(d.get(k, 0) + v, 3)
    cu = _DAU_DUNG.sub("", doc.SummaryInfo.Keywords or "").strip()
    doc.SummaryInfo.Keywords = f"{cu} PCCC_ONG_DUNG={json.dumps(d)}".strip()


# ------------------------------------------------------------------ vẽ theo danh sách thao tác
def kiem_thao_tac(ds):
    """Kiểm tra toàn bộ trước khi vẽ nét đầu tiên."""
    can = {"line": 2, "polyline": 2, "rect": 2, "circle": 1, "arc": 1, "text": 1, "block": 1, "dim": 3}
    for i, o in enumerate(ds, 1):
        loi = lambda s: LoiDuLieu(f"Thao tác {i} ({o.loai}): {s}")
        if any(len(p) != 2 or not all(math.isfinite(c) and abs(c) < 1e9 for c in p) for p in o.diem):
            raise loi("mỗi điểm phải là [x, y] hữu hạn")
        n = can.get(o.loai, 0)
        if len(o.diem) < n or o.loai in ("line", "rect", "dim") and len(o.diem) != n:
            raise loi(f"cần {n} điểm")
        if o.loai in ("circle", "arc") and not o.r > 0:
            raise loi("cần r > 0")
        if o.loai == "text" and (not o.noi_dung.strip() or not o.cao > 0):
            raise loi("cần noi_dung và cao > 0")
        if o.loai in ("layer", "block") and not o.ten:
            raise loi("cần ten")
        if o.loai == "block" and not o.ti_le > 0:
            raise loi("cần ti_le > 0")
        if o.layer:
            kiem_ten(o.layer)
        if o.loai == "layer":
            kiem_ten(o.ten)


def ve_thao_tac(v, ds):
    for o in ds:
        d, lop = o.diem, o.layer or "0"
        if o.loai == "layer":
            v.layer(o.ten, o.mau, o.net_in, o.kieu_net or None)
        elif o.loai == "line":
            v.line(lop, *d)
        elif o.loai == "polyline":
            v.poly(lop, d, o.kin, o.rong)
        elif o.loai == "rect":
            v.rect(lop, *d[0], *d[1])
        elif o.loai == "circle":
            for c in d:
                v.circle(lop, c, o.r)
        elif o.loai == "arc":
            v.arc(lop, d[0], o.r, o.goc, o.goc2)
        elif o.loai == "text":
            v.text(o.noi_dung, *d[0], o.cao, o.giua, o.goc, o.layer or CHU)
        elif o.loai == "block":
            for c in d:
                v.block(o.ten, *c, o.layer or None, o.ti_le, o.goc)
        elif o.loai == "dim":
            v.dim(*d, o.goc)


# ------------------------------------------------------------------ sprinkler và ống
def ve_bo_tri(v, bt, ngang=True, so_dau=1, danh_so=True, ghi_dn=True, tranh=()):
    """tranh: tọa độ ống cắt trục, nhãn trục né ra. Vẽ đầu phun, ống, nhãn của một phòng. Trả về số thứ tự tiếp theo."""
    x0, y0, x1, y1 = bt.phong
    for o in bt.ong:
        v.ong(o.dn, o.diem, o.vai_tro == "truc")
        (ax, ay), (bx, by) = o.diem
        dai, mx, my = math.dist(*o.diem), (ax + bx) / 2, (ay + by) / 2
        if not ghi_dn or dai < 700:
            continue
        if o.vai_tro == "nhanh":
            v.text(o.dn, *((mx - 200, my) if ngang else (mx, my - 200)), 170, goc=90 if ngang else 0)
        elif len(bt.ys if ngang else bt.xs) == 1:       # một hàng: trục chia đoạn, mỗi đoạn một cỡ
            v.text(o.dn, *((mx, my - 250) if ngang else (mx - 250, my)), 200, goc=0 if ngang else 90)
        else:
            us = bt.xs if ngang else bt.ys
            giua = [(a + b) / 2 for a, b in zip(us, us[1:])]
            thoang = [u for u in giua if all(abs(u - t) > 650 for t in tranh)] or giua
            if giua:
                for u in sorted({thoang[0], thoang[-1]}):
                    v.text(o.dn, *((u, my + 260) if ngang else (mx - 260, u)), 220, goc=0 if ngang else 90)
    n = so_dau
    for x, y in bt.dau:
        v.block("PC_SPRINKLER", x, y, "FP-SPRINKLER")
        if danh_so:
            trai = x1 - x < 1150                        # sát tường phải: đặt mã bên trái
            v.text(f"SP-{n:03d}", x + (-620 if trai else 620), y + 250, 170)
        n += 1
    return n


def chuoi_kt(v, moc, at_, vi_tri, goc, doc_theo):
    """Chuỗi kích thước; ô hẹp thì đưa số ra ngoài. at_/vi_tri: hàm u -> điểm."""
    hep = 1000 * v.k
    for i, (a, b) in enumerate(zip(moc, moc[1:])):
        tai = None
        if b - a < hep:
            u = a - 450 * v.k if i == 0 else b + 450 * v.k if i == len(moc) - 2 else None
            if u is not None:
                x, y = vi_tri(u)
                tai = (x, y + 205 * v.k) if doc_theo == "x" else (x - 205 * v.k, y)
        v.dim(at_(a), at_(b), vi_tri((a + b) / 2), goc, tai)


def ve_kich_thuoc(v, bt, t=0, ben_trai=False):
    x0, y0, x1, y1 = bt.phong
    k = v.k
    xk, h = (x0 - t, -1) if ben_trai else (x1 + t, 1)
    chuoi_kt(v, [x0, *bt.xs, x1], lambda u: (u, y0 - t), lambda u: (u, y0 - t - 1000 * k), 0, "x")
    v.dim((x0, y0 - t), (x1, y0 - t), ((x0 + x1) / 2, y0 - t - 1800 * k))
    chuoi_kt(v, [y0, *bt.ys, y1], lambda u: (xk, u), lambda u: (xk + h * 1600 * k, u), 90, "y")
    v.dim((xk, y0), (xk, y1), (xk + h * 2400 * k, (y0 + y1) / 2), 90)


def ve_bang(v, x, y, hang, cot, tieu_de):
    """Bảng trên layer FP-LEGEND, gốc trên-trái. Trả về y đáy bảng."""
    k, rh = v.k, 500 * v.k
    v.text(tieu_de, x, y, 350 * k, False, layer=LEGEND)
    top, xs = y - 500 * k, [x]
    for c in cot:
        xs.append(xs[-1] + c * k)
    for i in range(len(hang) + 1):
        v.line(LEGEND, (x, top - i * rh), (xs[-1], top - i * rh))
    for cx in xs:
        v.line(LEGEND, (cx, top), (cx, top - len(hang) * rh))
    for i, h in enumerate(hang):
        for j, s in enumerate(h):
            yy = top - (i + .5) * rh
            if j == 1 and i:
                v.text(s, xs[j] + 150 * k, yy, 220 * k, False, layer=LEGEND)
            else:
                v.text(s, (xs[j] + xs[j + 1]) / 2, yy, 220 * k, layer=LEGEND)
    return top - len(hang) * rh


COT_BANG = (900, 6600, 1400, 1500)


def hang_vat_tu(tk):
    """Kết quả thống kê (doc_ban_ve.thong_ke) -> các dòng bảng."""
    hang = [(b["ten"], b["dvt"], str(b["so_luong"])) for b in tk["thiet_bi"]]
    hang += [(f"Ống {o['co']}", "m", so_vn(o["tong_m"])) for o in tk["ong"]]
    return [("STT", "Vật tư", "ĐVT", "SL")] + [(str(i), *h) for i, h in enumerate(hang, 1)]


# ------------------------------------------------------------------ bản vẽ hoàn chỉnh một phòng
def ve_mat_bang(v, y, bt, hong, ts):
    """Kiến trúc, sprinkler, họng nước, kích thước. y: ThamSoPhong; ts: cao độ và số liệu đã tính."""
    L, B, T, k = y.dai, y.rong, y.tuong, v.k
    DW = y.cua_rong
    dx = (L - DW) / 2
    v.poly("A-WALL", [(dx, B), (0, B), (0, 0), (L, 0), (L, B), (dx + DW, B), (dx + DW, B + T),
                      (L + T, B + T), (L + T, -T), (-T, -T), (-T, B + T), (dx, B + T)], True)
    v.rect("A-DOOR", dx, B + T, dx + 40, B + T + DW)        # cửa mở ra ngoài
    v.arc("A-DOOR", (dx, B + T), DW, 0, 90)

    ve_bo_tri(v, bt, danh_so=y.danh_so, tranh=[x for x, _ in hong])
    vm = bt.nguon[1]
    for i, (x, yt) in enumerate(hong, 1):
        tren = yt == B
        ye = yt - 100 if tren else yt + 100
        v.ong("DN50", [(x, vm), (x, ye)])
        v.block("PC_HOSECAB", x, ye, "FP-HYDRANT")
        v.text("DN50", x - 200, (vm + ye) / 2, 170, goc=90)
        v.text(f"HN-{i:02d}", x, B + T + 250 if tren else -T - 250, 200)      # ngoài tường, không đè đầu phun
    phai = bt.nguon[0] > L
    nx = bt.nguon[0] + (-900 if phai else 900)          # chữ và van nằm ngoài phòng
    vx = nx + (-900 if phai else 900)
    v.block("PC_GATE", vx, vm, "FP-VALVE", 2)
    v.text("TỪ NGUỒN CẤP", nx, vm + 950, 200)
    v.text(ts["dn_vao"], nx, vm + 600, 200)

    ve_kich_thuoc(v, bt, T, phai)
    c = [0, dx, dx + DW, L]
    for a, b in zip(c, c[1:]):
        v.dim((a, B + T), (b, B + T), ((a + b) / 2, B + T + DW + 500 * k))
    y0 = B + T + DW + 500 * k
    v.text(y.tieu_de, L / 2, y0 + 1900 * k, 500 * k)
    v.text("BẢN VẼ SƠ BỘ - CẦN KỸ SƯ PCCC KIỂM TRA, TÍNH TOÁN THỦY LỰC VÀ THẨM DUYỆT", L / 2, y0 + 1050 * k, 250 * k)


def ve_ghi_chu(v, y, bt, tk, ts):
    k, nx, B = v.k, y.dai + y.tuong + 4500 * v.k, y.rong
    day = ve_bang(v, nx, B, hang_vat_tu(tk), COT_BANG, "BẢNG KHỐI LƯỢNG")
    yy = day - 900 * k
    v.text("CHÚ THÍCH", nx, yy, 350 * k, False, layer=LEGEND)
    muc = [(f"Ống {o['co']}", o["co"].split()[0]) for o in tk["ong"]]
    muc += [("Đầu phun sprinkler", "PC_SPRINKLER"), ("Van chặn", "PC_GATE")]
    if ts["so_hong"]:
        muc.append(("Tủ chữa cháy (họng nước vách tường DN50)", "PC_HOSECAB"))
    for s, ma in muc:
        yy -= 550 * k
        if ma in oc.DEV:
            v.block(ma, nx + 450 * k, yy, LEGEND, k)
        else:
            v.ong(ma, [(nx, yy), (nx + 900 * k, yy)], layer=LEGEND).color = ONG.get(ma, (6,))[0]
        v.text(s, nx + 1200 * k, yy, 220 * k, False, layer=LEGEND)
    yy -= 900 * k
    v.text("GHI CHÚ", nx, yy, 350 * k, False, layer=LEGEND)
    x0, y0 = bt.xs[0], bt.ys[0]
    gc = [f"Đơn vị: mm. Kích thước phòng lọt lòng, cao {y.cao:g}.",
          f"Đầu phun {ts['kieu']}, K={y.he_so_k:g}, cao độ +{ts['z_dau']} (giả định).",
          f"Đầu phun cách tường {x0} và {y0}.",
          f"Tim ống cao +{ts['z_ong']} (giả định); chiều dài ống gồm đoạn đứng.",
          f"Nhóm nguy cơ cháy {y.nhom} (TCVN 7336:2021), tường {y.tuong_chay}.",
          "Cỡ ống chọn theo số đầu phun, chưa tính thủy lực.",
          "Khối lượng chưa gồm phụ kiện và hao hụt."]
    if ts["so_hong"]:
        gc.append(f"Tâm họng nước cao 1250; mỗi điểm có {y.so_tia} họng trong R = {y.ban_kinh / 1000:g} m"
                  if not ts["thieu_phu"] else "CẢNH BÁO: họng nước CHƯA phủ hết phòng.")
    for i, s in enumerate(gc, 1):
        yy -= (650 if i == 1 else 480) * k
        v.text(f"{i}. {s}", nx, yy, 220 * k, False, layer=LEGEND)
