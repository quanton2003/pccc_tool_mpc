# -*- coding: utf-8 -*-
"""Trích xuất MỘT trang PDF: lớp chữ, OCR tiếng Việt (Tesseract có sẵn trong PyMuPDF).

PDF gốc chỉ được MỞ ĐỌC. Kết quả một trang:
  {"kieu": "chu" | "ocr" | "lai", "rong", "cao",
   "dong": [[x0, y0, x1, y1, cỡ chữ, đậm 0/1, "chữ", [[x0, "ô"], ...]?], ...],   # theo thứ tự đọc; phần tử 8 chỉ có ở dòng nhiều cột
Bảng được giữ bằng vị trí ngang của từng ô (phần tử 8). Đã thử find_tables của PyMuPDF: nó gộp/lệch cột ở bảng
có tiêu đề nhiều tầng (vd Bảng 2 TCVN 7336) nên không dùng cho số liệu kỹ thuật.
"""
import os
import re

import pymupdf

CHU_TOI_THIEU = 80          # trang có ít ký tự hơn mức này coi là trang ảnh
HINH_TOI_THIEU = 0.06       # hình chiếm trên 6% trang chữ thì OCR thêm phần hình
DPI_OCR = 250

pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)

# --- Phông TCVN3 (.VnTime, .VnArialH...) dùng trong tài liệu cũ -> Unicode
_T3 = ("\xb8\xb5\xb6\xb7\xb9\xa8\xbe\xbb\xbc\xbd\xc6\xa9\xca\xc7\xc8\xc9\xcb\xae\xd0\xcc\xce\xcf\xd1\xaa"
       "\xd5\xd2\xd3\xd4\xd6\xdd\xd7\xd8\xdc\xde\xe3\xdf\xe1\xe2\xe4\xab\xe8\xe5\xe6\xe7\xe9\xac\xed\xea"
       "\xeb\xec\xee\xf3\xef\xf1\xf2\xf4\xad\xf8\xf5\xf6\xf7\xf9\xfd\xfa\xfb\xfc\xfe\xa1\xa2\xa7\xa3\xa4\xa5\xa6")
_UN = ("áàảãạăắằẳẵặâấầẩẫậđéèẻẽẹê"
       "ếềểễệíìỉĩịóòỏõọôốồổỗộơớờ"
       "ởỡợúùủũụưứừửữựýỳỷỹỵĂÂĐÊÔƠƯ")
assert len(_T3) == len(_UN)
GACH_MO, GACH_DONG = "\u27e6", "\u27e7"      # ⟦…⟧: chữ bị GẠCH NGANG trong PDF (nội dung đã bãi bỏ)

BANG_T3 = {ord(a): b for a, b in zip(_T3, _UN)}
BANG_T3[ord("|")] = "ư"     # một số bản PDF đổi soft hyphen (ư) thành dấu gạch đứng


def doi_tcvn3(chu, phong):
    kq = chu.translate(BANG_T3)
    return kq.upper() if re.search(r"\.Vn\w*H\b", phong) else kq


def _gop_dong(kytu):
    """kytu: [(x0,y0,x1,y1,cỡ,đậm,ký tự,bị gạch)] của một dòng PDF -> các cụm chữ, tự chèn khoảng trắng theo khoảng cách."""
    cum, dang = [], None
    kytu = [list(k) for k in kytu]
    for i, k in enumerate(kytu):                # đánh dấu đầu/cuối mỗi đoạn bị gạch
        if k[7] and not k[6].isspace():
            truoc = next((q for q in reversed(kytu[:i]) if not q[6].strip(GACH_MO + GACH_DONG).isspace()), None)
            sau = next((q for q in kytu[i + 1:] if not q[6].isspace()), None)
            k[6] = ("" if truoc and truoc[7] else GACH_MO) + k[6] + ("" if sau and sau[7] else GACH_DONG)
    for x0, y0, x1, y1, z, dam, c, _ in kytu:
        if dang and (x0 - dang[2] > 1.6 * z or x0 < dang[0] - z):
            cum.append(dang)
            dang = None
        if dang is None:
            if c.isspace():
                continue
            dang = [x0, y0, x1, y1, z, dam, c]
            continue
        if not c.isspace() and not dang[6].endswith(" ") and x0 - dang[2] > 0.12 * z:
            dang[6] += " "
        dang[6] += " " if c.isspace() else c
        if not c.isspace():
            dang[2] = max(dang[2], x1)
            dang[1], dang[3] = min(dang[1], y0), max(dang[3], y1)
    if dang:
        cum.append(dang)
    return cum


def _chi_so_tren(ky):
    """Chữ số chỉ số trên: 10⁵ -> 10^5; m² -> m2; số chú thích chân trang -> [^8]."""
    kq, i = [], 0
    while i < len(ky):
        j = i
        while j < len(ky) and ky[j][8] and ky[j][6].isdigit():
            j += 1
        if j == i:
            kq.append(ky[i][:8])
            i += 1
            continue
        so, truoc = "".join(k[6] for k in ky[i:j]), kq[-1][6] if kq else " "
        k3 = "".join(k[6] for k in kq[-3:])
        if truoc.isdigit():
            so = "^" + so
        elif truoc != "(" and not re.search(r"(?:^|[^\w])[kcdm]?m$", k3):
            so = f"[^{so}]"
        a, b = ky[i], ky[j - 1]
        kq.append((a[0], a[1], b[2], b[3], *a[4:6], so, a[7]))
        i = j
    return kq


def _xep_dong(cum):
    """Ghép các cụm cùng hàng thành một dòng; khe hở lớn thành 3 khoảng trắng để còn thấy cột."""
    cum = sorted((c for c in cum if c[6].strip()), key=lambda c: ((c[1] + c[3]) / 2, c[0]))
    hang = []
    for c in cum:
        giua, cao = (c[1] + c[3]) / 2, max(1, c[3] - c[1])
        for h in reversed(hang[-3:]):
            if abs(h["giua"] - giua) < 0.4 * min(cao, h["cao"]):
                h["cum"].append(c)
                break
        else:
            hang.append({"giua": giua, "cao": cao, "cum": [c]})
    kq = []
    for h in hang:
        cs = sorted(h["cum"], key=lambda c: c[0])
        chu, cuoi = "", None
        for c in cs:
            khe = 0 if cuoi is None else c[0] - cuoi
            chu += ("" if cuoi is None else "   " if khe > 1.6 * c[4] else " ") + re.sub(r"\s+", " ", c[6]).strip()
            cuoi = c[2]
        lon = max(cs, key=lambda c: len(c[6]))
        kq.append([round(min(c[0] for c in cs), 1), round(min(c[1] for c in cs), 1), round(cuoi, 1),
                   round(max(c[3] for c in cs), 1), round(lon[4], 1), int(lon[5]), chu]
                  + ([[[round(c[0], 1), re.sub(r"\s+", " ", c[6]).strip()] for c in cs]] if "   " in chu else []))
    return kq


def _cum_trang(trang, tcvn3=False, doi=None):
    cum = []
    for bl in trang.get_text("rawdict", flags=pymupdf.TEXT_COLLECT_STYLES)["blocks"]:
        for l in bl.get("lines", []):
            if abs(l["dir"][0]) < 0.9:          # chữ xoay dọc (dấu bản quyền ở lề)
                continue
            ky = []
            for sp in l["spans"]:
                vn3 = tcvn3
                dam = 1 if sp["flags"] & 16 or "bold" in sp["font"].lower() else 0
                gach = not doi and bool(sp.get("char_flags", 0) & 1)
                for c in sp["chars"]:
                    ch = doi_tcvn3(c["c"], sp["font"]) if vn3 else c["c"]
                    x0, y0, x1, y1 = c["bbox"]
                    z = sp["size"]
                    if doi:
                        x0, y0, x1, y1, z = doi[0] + x0 * doi[2], doi[1] + y0 * doi[2], doi[0] + x1 * doi[2], doi[1] + y1 * doi[2], z * doi[2]
                    ky.append((x0, y0, x1, y1, z, dam, ch, gach, not doi and bool(sp["flags"] & 1)))
            cum += _gop_dong(_chi_so_tren(ky))
    return cum


def _ocr(trang, tessdata, vung=None):
    px = trang.get_pixmap(dpi=DPI_OCR, colorspace=pymupdf.csRGB, alpha=False, clip=vung)
    if px.width < 40 or px.height < 40:
        return []
    with pymupdf.open("pdf", px.pdfocr_tobytes(language="vie", tessdata=str(tessdata), compress=False)) as d:
        t = d[0]
        v = vung or trang.rect
        return _cum_trang(t, doi=(v.x0, v.y0, v.width / t.rect.width))


def trich_trang(duong_dan, so, tessdata):
    """so tính từ 0. tessdata=None thì bỏ qua OCR."""
    with pymupdf.open(duong_dan) as d:
        t = d[so]
        phong = [f[3].split("+")[-1] for f in t.get_fonts()]
        # Chỉ coi là TCVN3 khi trang thực sự chứa mã TCVN3: nhiều file nhúng phông tên .Vn nhưng chữ đã là Unicode.
        tho = t.get_text()
        t3 = any(p.startswith(".Vn") for p in phong) and len(re.findall("[\xb5-\xb9\xa8\xae\xad|]", tho)) > \
            5 * len(re.findall("[\u1ea0-\u1ef9]", tho))
        kq = {"kieu": "chu", "rong": round(t.rect.width, 1), "cao": round(t.rect.height, 1), "dong": []}
        if len("".join(tho.split())) < CHU_TOI_THIEU:
            co_hinh = bool(t.get_image_info()) or len(t.get_drawings()) > 20
            if co_hinh and tessdata:
                kq["kieu"] = "ocr"
                kq["dong"] = _xep_dong(_ocr(t, tessdata))
            elif co_hinh:
                kq["kieu"] = "thieu_ocr"
            else:
                kq["dong"] = _xep_dong(_cum_trang(t, t3))
            return kq
        cum = _cum_trang(t, t3)
        if tessdata:
            for im in t.get_image_info():
                v = pymupdf.Rect(im["bbox"]) & t.rect
                if abs(v) <= HINH_TOI_THIEU * abs(t.rect):
                    continue
                # Ảnh nền trùm cả trang đã có lớp chữ thì không OCR lại
                if sum(len(c[6]) for c in cum if v.contains(pymupdf.Rect(c[:4]).tl)) > 200:
                    continue
                them = [c for c in _ocr(t, tessdata, v) if len(re.findall(r"\w", c[6])) >= 2]
                if them:
                    cum += them
                    kq["kieu"] = "lai"
        kq["dong"] = _xep_dong(cum)
        return kq


def khoi_dong_tien_trinh():
    """Chạy ở mức ưu tiên thấp để không làm chậm AutoCAD và các ứng dụng khác."""
    os.environ["OMP_NUM_THREADS"] = "1"
    try:
        import win32api, win32process
        win32process.SetPriorityClass(win32api.GetCurrentProcess(), win32process.BELOW_NORMAL_PRIORITY_CLASS)
    except Exception:
        pass
    try:                                    # chặn cảnh báo của Tesseract in ra stderr
        os.dup2(os.open(os.devnull, os.O_WRONLY), 2)
    except OSError:
        pass


def viec_trang(a):
    duong_dan, so, tessdata = a
    try:
        if tessdata:                    # Tesseract không mở được đường dẫn có dấu tiếng Việt: đứng ngay tại thư mục đó (tiến trình con)
            duong_dan = os.path.abspath(duong_dan)
            os.chdir(tessdata)
            tessdata = "."
        return so, trich_trang(duong_dan, so, tessdata), None
    except Exception as e:
        return so, None, f"{type(e).__name__}: {e}"
