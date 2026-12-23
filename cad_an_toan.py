"""Lớp truy cập AutoCAD an toàn, dựng trên quy_trinh/acad_com.py.

- Mọi lời gọi COM chạy trên MỘT luồng riêng (yêu cầu của COM) và không chặn giao tiếp stdio.
- Chỉ ghi vào "bản làm việc": bản vẽ do MCP tạo (có dấu) và chưa lưu hoặc nằm trong thư mục xuất.
- Lưu luôn ra tên file mới. Không có hàm nào gửi lệnh/LISP hay lệnh hệ thống theo yêu cầu.
"""
import asyncio
import contextlib
import ctypes
import json
import logging
import re
import shutil
import struct
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

GOC = Path(__file__).resolve().parent
sys.path.insert(0, str(GOC / "quy_trinh"))

import pythoncom  # noqa: E402
import pywintypes  # noqa: E402
import win32gui  # noqa: E402
import win32ui  # noqa: E402
import win32com.client  # noqa: E402
from win32com.client import VARIANT  # noqa: E402

import acad_com  # noqa: E402

# Bộ lọc COM bên dưới đã chờ AutoCAD bận ở MỌI lời gọi, nên retry() chỉ cần thử lại vài lần.
# Phải thay trước khi các script trong quy_trinh/ import retry.
_retry_goc = acad_com.retry
acad_com.retry = lambda fn, tries=3, wait=0.25: _retry_goc(fn, min(tries, 3), wait)

from acad_com import retry, wait_ready  # noqa: E402
from pccc_tinh import LoiDuLieu  # noqa: E402

DAU = "PCCC_MCP_BAN_LAM_VIEC"           # tên RegApp đánh dấu bản làm việc (không hiện trên bản vẽ)
DUOI_BAN = r"_v\d+$"                   # đuôi tự thêm khi trùng tên
_doc_hien_tai = None                    # Name của bản làm việc gần nhất
log = logging.getLogger("autocad_pccc")
log.propagate = False


class LoiCAD(Exception):
    """Lỗi đã dự kiến; nội dung được trả cho Claude."""


# ------------------------------------------------------------------ cấu hình
def doc_cau_hinh():
    f = GOC / "cau_hinh.json"
    ch = json.loads(f.read_text(encoding="utf-8-sig")) if f.exists() else {}
    return {"thu_muc_xuat": Path(ch.get("thu_muc_xuat") or Path.home() / "Documents" / "PCCC_AutoCAD").resolve(),
            "thu_muc_kien_thuc": Path(ch["thu_muc_kien_thuc"]).resolve() if ch.get("thu_muc_kien_thuc") else None,
            "thu_muc_block": Path(ch["thu_muc_block"]).resolve() if ch.get("thu_muc_block") else None,
            "o_mang_cho_phep": [str(p).lower().rstrip("\\") + "\\" for p in ch.get("o_mang_cho_phep", [])],
            "block_cong_ty": {k.upper(): v for k, v in ch.get("block_cong_ty", {}).items()}}


CAU_HINH = doc_cau_hinh()
XUAT = CAU_HINH["thu_muc_xuat"]


# ------------------------------------------------------------------ luồng COM
CHO_BAN_MS = 10000                      # chờ tối đa cho một lời gọi bị AutoCAD từ chối vì bận


def _tao_bo_loc():
    """IMessageFilter: AutoCAD bận thì COM tự gọi lại (lời gọi bị từ chối chưa hề được thực hiện)."""
    P, D = ctypes.c_void_p, ctypes.c_uint32
    H = ctypes.WINFUNCTYPE
    ham = [H(ctypes.c_long, P, P, ctypes.POINTER(P))(lambda t, iid, ra: (ra.__setitem__(0, t), 0)[1]),
           H(D, P)(lambda t: 1), H(D, P)(lambda t: 1),
           H(D, P, D, P, D, P)(lambda t, loai, task, tick, info: 0),                          # SERVERCALL_ISHANDLED
           H(D, P, P, D, D)(lambda t, task, tick, loai: 100 if tick < CHO_BAN_MS else 0xFFFFFFFF),
           H(D, P, P, D, D)(lambda t, task, tick, loai: 2)]                                   # PENDINGMSG_WAITDEFPROCESS
    bang = (P * 6)(*(ctypes.cast(h, P) for h in ham))
    return (P * 1)(ctypes.addressof(bang)), bang, ham


_bo_loc = _tao_bo_loc()                 # giữ tham chiếu suốt đời tiến trình


def _khoi_tao_luong():
    pythoncom.CoInitialize()
    hr = ctypes.windll.ole32.CoRegisterMessageFilter(ctypes.byref(_bo_loc[0]), None)
    if hr:
        log.warning("Không đăng ký được bộ lọc COM: %#x", hr & 0xFFFFFFFF)


_luong = ThreadPoolExecutor(1, "autocad-com", initializer=_khoi_tao_luong)


def _boc(fn):
    try:
        return fn()
    except (LoiCAD, LoiDuLieu) as e:
        raise LoiCAD(str(e)) from e
    except SystemExit as e:                 # các script sẵn có báo lỗi bằng SystemExit
        raise LoiCAD(str(e)) from None
    except pywintypes.com_error as e:
        log.exception("Lỗi COM")
        if e.hresult in acad_com._BUSY:
            raise LoiCAD("AutoCAD đang bận hoặc đang mở hộp thoại. Đóng hộp thoại / nhấn ESC rồi thử lại.") from e
        chi_tiet = (e.excepinfo[2] if e.excepinfo else None) or e.strerror
        raise LoiCAD(f"AutoCAD báo lỗi: {chi_tiet}") from e
    except TimeoutError as e:
        raise LoiCAD("AutoCAD không phản hồi kịp. Kiểm tra hộp thoại đang mở rồi thử lại.") from e
    except (AttributeError, OSError) as e:
        log.exception("Lỗi khi điều khiển AutoCAD")
        raise LoiCAD(f"Không thực hiện được: {e}") from e


async def chay(fn, *a, **kw):
    return await asyncio.get_running_loop().run_in_executor(_luong, _boc, partial(fn, *a, **kw))


# ------------------------------------------------------------------ bản vẽ
def ung_dung():
    app = acad_com.connect()
    cho_ban_hien_hanh(app)
    return app


def cho_ban_hien_hanh(app, toi_da=10):
    """Ngay sau SaveAs/Open/Close, ActiveDocument có thể báo "Failed to get the Document object"."""
    het = time.time() + toi_da
    while True:
        try:
            if not app.Documents.Count or app.ActiveDocument.Name:
                return
        except (AttributeError, pywintypes.com_error):
            if time.time() > het:
                raise
        time.sleep(0.2)


def cac_ban_ve(app):
    return [retry(lambda i=i: app.Documents.Item(i)) for i in range(retry(lambda: app.Documents.Count))]


def _co_dau(doc):
    return any(r.Name == DAU for r in doc.RegisteredApplications)


def trong_thu_muc_xuat(path):
    return Path(path).resolve().is_relative_to(XUAT)


def la_ban_lam_viec(doc):
    return (not doc.FullName or trong_thu_muc_xuat(doc.FullName)) and not doc.ReadOnly and _co_dau(doc)


def tim(app, ten=""):
    """Bản vẽ đang mở theo tên; không có tên -> bản làm việc gần nhất, rồi đến bản hiện hành."""
    ds = cac_ban_ve(app)
    if not ds:
        raise LoiCAD("AutoCAD chưa mở bản vẽ nào. Dùng cad_chuan_bi_ban_ve để tạo bản mới.")
    if ten:
        for d in ds:
            if ten.lower() in (d.Name.lower(), d.FullName.lower()):
                return d
        raise LoiCAD(f"Không thấy bản vẽ '{ten}' đang mở. Đang mở: {', '.join(d.Name for d in ds)}")
    return next((d for d in ds if d.Name == _doc_hien_tai), None) or app.ActiveDocument


def tim_de_ghi(app, ten=""):
    doc = tim(app, ten)
    if not la_ban_lam_viec(doc):
        raise LoiCAD(f"TỪ CHỐI: '{doc.Name}' là bản vẽ của người dùng, MCP không sửa trực tiếp. "
                     "Gọi cad_chuan_bi_ban_ve với đường dẫn file để làm trên bản sao, hoặc để trống để tạo bản mới.")
    kich_hoat(app, doc)
    return doc


def kich_hoat(app, doc):
    global _doc_hien_tai
    if app.ActiveDocument.Name != doc.Name:
        retry(lambda: doc.Activate())
        wait_ready(app, doc)
    if la_ban_lam_viec(doc):
        _doc_hien_tai = doc.Name


def ten_sach(ten):
    ten = re.sub(r"\.dwg$", "", (ten or "").strip(), flags=re.I)
    ten = re.sub(r"[^\w\- ]+", "_", ten).strip(" _")[:80]
    if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", ten, re.I):
        ten = "_" + ten
    return ten or "Ban_ve_PCCC"


def ten_moi(ten, duoi=".dwg"):
    """Đường dẫn chưa tồn tại trong thư mục xuất: Ten.dwg, Ten_v2.dwg, ... (không dùng _02: dễ nhầm với tên tầng)"""
    XUAT.mkdir(parents=True, exist_ok=True)
    ten = ten_sach(ten)
    p, i = XUAT / (ten + duoi), 1
    while p.exists():
        i += 1
        p = XUAT / f"{ten}_v{i}{duoi}"
    return p


def kiem_tra_nguon(duong_dan):
    """File .dwg được phép đọc. Ổ mạng \\\\may\\thu_muc phải khai báo trong cau_hinh.json."""
    s = str(duong_dan).strip().strip('"').replace("/", "\\")
    if s.startswith("\\\\") and not any((s.lower() + "\\").startswith(g) for g in CAU_HINH["o_mang_cho_phep"]):
        raise LoiCAD("Đường dẫn mạng chưa được cho phép. Thêm thư mục vào 'o_mang_cho_phep' trong cau_hinh.json.")
    p = Path(s)
    if not p.is_absolute() or p.suffix.lower() != ".dwg":
        raise LoiCAD("Cần đường dẫn đầy đủ tới file .dwg.")
    if ".." in p.parts or not p.is_file():
        raise LoiCAD(f"Không tìm thấy file: {p}")
    return p


def ban_moi(app):
    global _doc_hien_tai
    doc = acad_com.new_metric_doc(app)
    retry(lambda: doc.RegisteredApplications.Add(DAU))
    doc.SetVariable("INSUNITS", 4)
    doc.SetVariable("MEASUREMENT", 1)
    _doc_hien_tai = doc.Name
    return doc


def noi_xref(doc, thu_muc):
    """Bản sao nằm ở thư mục khác nên xref ghi đường dẫn tương đối (hoặc nằm cạnh file gốc) bị mất: trỏ lại theo
    thư mục file gốc. Chỉ sửa trong bản sao. -> (đã nối lại, không tìm thấy)"""
    noi, mat, tm = [], [], [Path(thu_muc)]
    ds = [(b, Path(retry(lambda: b.Path))) for b in doc.Blocks if b.IsXRef]
    tm += [p.parent for _, p in ds if p.is_absolute() and p.is_file()]
    for b, p in ds:
        if p.is_absolute() and p.is_file():
            continue
        dich = next((q.resolve() for t in tm for q in (t / p, t / p.name) if q.is_file()), None)
        if not dich:
            mat.append(str(p))
            continue
        try:
            b.Path = str(dich)
            retry(lambda: b.Reload())
            noi.append(b.Name)
            tm.append(dich.parent)
        except (AttributeError, pywintypes.com_error) as e:
            log.warning("Không nối lại được xref %s: %s", b.Name, e)
            mat.append(str(p))
    return noi, mat


def ban_sao(app, duong_dan):
    """Sao file gốc sang thư mục xuất rồi mở BẢN SAO; file gốc chỉ được đọc. -> (gốc, bản sao, xref đã nối, xref mất)"""
    global _doc_hien_tai
    goc = kiem_tra_nguon(duong_dan)
    dich = ten_moi(goc.stem + "_AI")
    with open(goc, "rb") as r, open(dich, "xb") as w:       # "xb": không bao giờ ghi đè
        shutil.copyfileobj(r, w)
    doc = retry(lambda: app.Documents.Open(str(dich)))
    wait_ready(app, doc, 90)
    retry(lambda: doc.RegisteredApplications.Add(DAU))
    _doc_hien_tai = doc.Name
    noi, mat = noi_xref(doc, goc.parent)
    wait_ready(app, doc, 90)
    return goc, doc, noi, mat


def luu(app, doc, ten=""):
    """Luôn lưu ra file mới trong thư mục xuất."""
    global _doc_hien_tai
    if not la_ban_lam_viec(doc):
        raise LoiCAD("TỪ CHỐI: chỉ lưu được bản làm việc do MCP tạo.")
    if not ten:
        ten = re.sub(DUOI_BAN, "", Path(doc.FullName).stem) if doc.FullName else "Ban_ve_PCCC"
    p = ten_moi(ten)
    acad_com.save_as(app, doc, p)
    cho_ban_hien_hanh(app)
    if not p.exists() or Path(doc.FullName).resolve() != p:
        raise LoiCAD(f"AutoCAD không tạo được file {p}")
    _doc_hien_tai = doc.Name
    return p


@contextlib.contextmanager
def mo_de_doc(app, duong_dan="", ten=""):
    """Bản vẽ để đọc. File chưa mở thì mở chỉ đọc và tự đóng lại, không lưu."""
    if not duong_dan:
        doc = tim(app, ten)
        kich_hoat(app, doc)
        yield doc
        return
    p = kiem_tra_nguon(duong_dan)
    for d in cac_ban_ve(app):
        if d.FullName and Path(d.FullName).resolve() == p.resolve():
            kich_hoat(app, d)
            yield d
            return
    truoc = app.ActiveDocument if app.Documents.Count else None
    doc = retry(lambda: app.Documents.Open(str(p), True))
    try:
        wait_ready(app, doc, 90)
        yield doc
    finally:
        retry(lambda: doc.Close(False))                     # chính MCP vừa mở, chỉ đọc
        if truoc is not None:
            wait_ready(app, truoc)
            retry(lambda: truoc.Activate())


# ------------------------------------------------------------------ đối tượng COM nhanh
class DT:
    """Đối tượng AutoCAD gọi thẳng IDispatch với mã thành viên nhớ sẵn theo loại.

    win32com tra lại thư viện kiểu cho TỪNG đối tượng (chậm khoảng 4 lần khi vẽ/đọc hàng trăm đối tượng).
    """
    __slots__ = ("o", "loai")
    _ma = {}

    def __init__(self, o, loai=None):
        object.__setattr__(self, "o", getattr(o, "_oleobj_", o))
        object.__setattr__(self, "loai", loai or "?")
        if not loai:
            object.__setattr__(self, "loai", self.ObjectName)

    def _id(self, ten):
        khoa = ("?" if ten == "ObjectName" else self.loai, ten)
        if khoa not in DT._ma:
            try:
                DT._ma[khoa] = retry(lambda: self.o.GetIDsOfNames(ten))
            except pywintypes.com_error as e:
                if e.hresult == -2147352570:                # DISP_E_UNKNOWNNAME
                    raise AttributeError(ten) from None
                raise
        return DT._ma[khoa]

    def __getattr__(self, ten):
        i = self._id(ten)
        return retry(lambda: self.o.Invoke(i, 0, pythoncom.DISPATCH_PROPERTYGET, 1))

    def __setattr__(self, ten, gt):
        i = self._id(ten)
        retry(lambda: self.o.Invoke(i, 0, pythoncom.DISPATCH_PROPERTYPUT, 0, gt))

    def goi(self, ten, *a):
        """Gọi phương thức; kết quả là đối tượng thì trả về DT."""
        i = self._id(ten)
        kq = retry(lambda: self.o.Invoke(i, 0, pythoncom.DISPATCH_METHOD, 1, *a))
        return DT(kq, ten) if isinstance(kq, pythoncom.TypeIIDs[pythoncom.IID_IDispatch]) else kq

    def hop(self):
        """Hộp bao (x0, y0, x1, y1)."""
        lo, hi = retry(lambda: win32com.client.Dispatch(self.o).GetBoundingBox())
        return *lo[:2], *hi[:2]


# ------------------------------------------------------------------ chọn đối tượng
def _thoat(s):
    return re.sub(r"([#@.*?~\[\],`-])", r"`\1", s)


def chon(doc, loai="", layer=""):
    """Danh sách đối tượng ModelSpace theo loại DXF ("INSERT", "LINE,ARC") và tên layer chính xác."""
    ten = "PCCC_MCP_SS"
    with contextlib.suppress(pywintypes.com_error):
        doc.SelectionSets.Item(ten).Delete()
    ma, gt = [410], ["Model"]
    if loai:
        ma.append(0), gt.append(loai)
    if layer:
        ma.append(8), gt.append(_thoat(layer))
    ss = retry(lambda: doc.SelectionSets.Add(ten))
    khong = VARIANT(pythoncom.VT_EMPTY, None)
    retry(lambda: ss.Select(5, khong, khong, VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_I2, ma),
                            VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_VARIANT, gt)))
    return ss


# ------------------------------------------------------------------ ảnh
def _png(w, h, bgrx):
    """BGRX -> PNG RGB bằng thư viện chuẩn (không cần cài Pillow)."""
    rgb = bytearray(w * h * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgrx[2::4], bgrx[1::4], bgrx[0::4]
    dong = b"".join(b"\0" + bytes(rgb[i * w * 3:(i + 1) * w * 3]) for i in range(h))
    khoi = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return (b"\x89PNG\r\n\x1a\n" + khoi(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + khoi(b"IDAT", zlib.compress(dong, 9)) + khoi(b"IEND", b""))


def chup(app, doc, vung=None, rong=1200):
    """PNG vùng vẽ (cắt bỏ ribbon, bảng lệnh). vung=(x0,y0,x1,y1) hoặc None = toàn bộ."""
    kich_hoat(app, doc)
    if app.WindowState == 2:                                # acMin
        app.WindowState = 3
    if vung:
        retry(lambda: app.ZoomWindow(acad_com.pt(*vung[:2]), acad_com.pt(*vung[2:])))
        wait_ready(app, doc)
    else:
        acad_com.zoom_all(app, doc)
    hwnd = app.HWND
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    w, h = r - l, b - t
    hdc = win32gui.GetWindowDC(hwnd)
    src = win32ui.CreateDCFromHandle(hdc)
    mem, nho = src.CreateCompatibleDC(), src.CreateCompatibleDC()
    b1, b2 = win32ui.CreateBitmap(), win32ui.CreateBitmap()
    try:
        b1.CreateCompatibleBitmap(src, w, h)
        mem.SelectObject(b1)
        if not ctypes.windll.user32.PrintWindow(hwnd, mem.GetSafeHdc(), 2):
            raise LoiCAD("Không chụp được cửa sổ AutoCAD.")
        x0, y0, x1, y1 = win32gui.GetWindowRect(doc.HWND)
        x0, y0, x1, y1 = max(x0 - l, 0), max(y0 - t, 0), min(x1 - l, w), min(y1 - t, h)
        if x1 - x0 < 100 or y1 - y0 < 100:
            x0, y0, x1, y1 = 0, 0, w, h
        k = min(1, rong / (x1 - x0))
        nw, nh = int((x1 - x0) * k), int((y1 - y0) * k)
        b2.CreateCompatibleBitmap(src, nw, nh)
        nho.SelectObject(b2)
        ctypes.windll.gdi32.SetStretchBltMode(nho.GetSafeHdc(), 4)      # HALFTONE
        nho.StretchBlt((0, 0), (nw, nh), mem, (x0, y0), (x1 - x0, y1 - y0), 0x00CC0020)
        return _png(nw, nh, b2.GetBitmapBits(True))
    finally:
        nho.DeleteDC(), mem.DeleteDC(), src.DeleteDC()
        win32gui.ReleaseDC(hwnd, hdc)
        win32gui.DeleteObject(b1.GetHandle()), win32gui.DeleteObject(b2.GetHandle())
