# -*- coding: utf-8 -*-
"""Từ các trang đã trích -> thông tin tài liệu + các đoạn theo chương / mục / điều / bảng / phụ lục.

Không dùng AI: chỉ theo số điều khoản và thứ tự của chúng. Mỗi đoạn giữ đường mục (chương > mục > điều)
và trang PDF đầu-cuối để trích dẫn được.
"""
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher

PB_CHIA = 5                 # tăng khi cách chia đoạn đổi: chỉ chia lại, không OCR lại
DAI_DOAN = 1400
DAI_BANG = 3200


def bo_dau(s):
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if not unicodedata.combining(c))


def chuan(s):
    return re.sub(r"[^a-z0-9]+", " ", bo_dau(s).lower()).strip()


# ---------------------------------------------------------------- mã tiêu chuẩn
_MA = re.compile(r"\b(QCVN|TCVN|TCXDVN|TCXD|QCXDVN|NFPA)\s*(?:ISO\s*)?(\d{1,5}(?:\s?-\s?\d{1,3})?)\s*(?:[:\-–]\s*|\s)\s*((?:19|20)\d{2})"
                 r"(?:\s*/\s*([A-ZĐ]{2,6}))?")


def tim_ma(s):
    """-> [(mã chuẩn hóa, loại, số, năm)] theo thứ tự xuất hiện."""
    kq = []
    for m in _MA.finditer(s):
        so = re.sub(r"\s", "", m[2])
        co_quan = m[4] if m[1] == "QCVN" else None
        ma = f"NFPA {so} ({m[3]})" if m[1] == "NFPA" else f"{m[1]} {so}:{m[3]}" + (f"/{co_quan}" if co_quan else "")
        kq.append((ma, m[1], so, int(m[3])))
    return kq


# ---------------------------------------------------------------- dựng chữ của trang
def _dong_chu(d):
    """Dòng nhiều cột được đặt theo đúng vị trí ngang để bảng không lệch cột."""
    if len(d) < 8:
        return d[6]
    s = ""
    for x, t in d[7]:
        cot = int(x / 6.5)
        s += (" " * max(3, cot - len(s)) if s else "") + t
    return s


def _la_hai_cot(tr):
    W = tr["rong"]
    hai = sum(1 for d in tr["dong"] if len(d) > 7 and any(0.47 * W < x < 0.6 * W for x, _ in d[7]))
    return len(tr["dong"]) >= 20 and hai >= 0.45 * len(tr["dong"])


def _tach_hai_cot(tr, hai_cot):
    """Trang in hai cột (NFPA): đọc hết cột trái rồi sang cột phải."""
    W, dong = tr["rong"], tr["dong"]
    if not hai_cot:
        return dong
    hai = [d for d in dong if len(d) > 7 and any(0.47 * W < x < 0.6 * W for x, _ in d[7])]
    if len(hai) < 0.12 * len(dong):
        return dong
    kq, trai, phai = [], [], []
    for d in dong:
        o = d[7] if len(d) > 7 else [[d[0], d[6]]]
        if len(o) == 1 and d[0] < 0.42 * W and d[2] > 0.62 * W:      # dòng trùm cả hai cột
            kq += trai + phai + [d]
            trai, phai = [], []
            continue
        for ds, phan in ((trai, [c for c in o if c[0] <= 0.47 * W]), (phai, [c for c in o if c[0] > 0.47 * W])):
            if phan:
                ds.append([phan[0][0], d[1], d[2], d[3], d[4], d[5], "   ".join(c[1] for c in phan)] + ([phan] if len(phan) > 1 else []))
    return kq + trai + phai


_SO_TRANG = re.compile(r"^\W{0,3}(?:Page\s+)?(\d{1,3}|[ivxl]{1,6})(?:\s+of\s+\d+)?\W{0,3}$", re.I)


# Lỗi dấu lặp lại của OCR. Chỉ gồm chữ không thể đúng trong văn bản kỹ thuật hoặc đã rõ nhờ chữ bên cạnh;
# KHÔNG đụng tới số, đơn vị (m? có thể là m² hoặc m³). Kết quả OCR thô vẫn giữ nguyên trong bảng trang_tho.
_OCR_TU = {"tằng": "tầng", "tẳng": "tầng", "ngằm": "ngầm", "hằm": "hầm", "chuẳn": "chuẩn", "chuản": "chuẩn", "chuân": "chuẩn", "vả": "và",
           "nều": "nếu", "néu": "nếu", "nhắt": "nhất", "hảnh": "hành", "khẳn": "khẩn", "ồng": "ống", "óng": "ống", "đói": "đối"}
_OCR_CUM = [(re.compile(rf"\b{a}\b", re.I), b) for a, b in (
    ("đồi(?= (?:với|tượng)\\b)", "đối"), ("bồ(?= trí\\b)", "bố"), ("(?<=mặt )đắt", "đất"), ("(?<=lô )đắt", "đất"), ("l[ồỗ]i(?= (?:ra|đi|vào)\\b)", "lối"),
    ("(?<=cung )cắp", "cấp"), ("cắp(?= (?:nước|điện)\\b)", "cấp"), ("(?<=khẩn )cắp", "cấp"), ("t[ồó]i(?= thiểu\\b)", "tối"), ("(?<=tối )thi[ềê]u", "thiểu"),
    ("(?<=hệ )th[ồó]ng", "thống"), ("bu[ôỗ]ng(?= thang\\b)", "buồng"), ("chắt(?= (?:lỏng|cháy|khí|thải|độc)\\b)", "chất"), ("(?<=môi )chát", "chất"),
    ("(?<=không )thắp(?= hơn\\b)", "thấp"), ("(?<=có )thẻ", "thể"), ("(?<=xăng )dâu", "dầu"))]
_OCR_TU_RE = re.compile(r"\b(?:" + "|".join(_OCR_TU) + r")\b", re.I)


def sua_dau_ocr(s):
    def nhu(cu, moi):
        return moi.upper() if cu.isupper() and len(cu) > 1 else moi[0].upper() + moi[1:] if cu[0].isupper() else moi
    s = _OCR_TU_RE.sub(lambda m: nhu(m[0], _OCR_TU[m[0].lower()]), s)
    for r, b in _OCR_CUM:
        s = r.sub(lambda m: nhu(m[0], b), s)
    return s


def don_trang(trang):
    """trang: [dict thô] -> [{"dong": [...], "so_in": str|None, "dau": chữ đầu trang}] đã bỏ đầu/chân trang lặp lại."""
    n = len(trang)
    for t in trang:                             # một số PDF dùng dấu tổ hợp: đưa hết về dạng dựng sẵn
        for d in t["dong"]:
            d[6] = unicodedata.normalize("NFC", d[6])
            for o in d[7] if len(d) > 7 else ():
                o[1] = unicodedata.normalize("NFC", o[1])
            if t["kieu"] == "ocr":
                d[6] = sua_dau_ocr(d[6])
                for o in d[7] if len(d) > 7 else ():
                    o[1] = sua_dau_ocr(o[1])
    # Chỉ tách cột khi cả tài liệu in hai cột; một trang bảng biểu đơn lẻ thì giữ nguyên hàng
    hai_cot = sum(map(_la_hai_cot, trang)) > 0.4 * n
    tat = [_tach_hai_cot(t, hai_cot) for t in trang]
    dem = Counter()
    khoa = lambda d: re.sub(r"\d+", "#", chuan(d[6]))
    for ds in tat:
        dem.update({khoa(d) for d in ds[:3] + ds[-3:]})
    lap = {k for k, v in dem.items() if k and v >= max(4, 0.15 * n)}
    kq = []
    for ds, tr in zip(tat, trang):
        so_in, bien, giu = None, [], []
        for i, d in enumerate(ds):
            if i < 3 or i >= len(ds) - 3:
                m = _SO_TRANG.match(d[6])
                if m and not so_in:
                    so_in = m[1]
                    continue
                if khoa(d) in lap or re.fullmatch(r"\W*" + _MA.pattern + r"\W*", d[6]):
                    bien.append(d[6])
                    continue
            if re.search(r"\w", d[6]):
                giu.append(d)
        kq.append({"dong": giu, "so_in": so_in, "dau": "\n".join(bien), "kieu": tr["kieu"], "rong": tr["rong"]})
    return kq


# ---------------------------------------------------------------- nhận diện tài liệu
def nhan_dien(ten_file, sach):
    dau = "\n".join(d[6] for t in sach[:4] for d in t["dong"])
    bien = Counter(m for t in sach for m in {x[0] for x in tim_ma(t["dau"])})
    ma_dau = tim_ma(dau)
    ma_file = tim_ma(ten_file.replace("_", " ").replace(".", " "))
    phieu = Counter()
    for m, v in bien.items():
        phieu[m] += 3 * v
    for i, m in enumerate(ma_dau[:4]):
        phieu[m[0]] += 6 - i
    for m in ma_file:
        so = [k for k in phieu if k.split("/")[0] == m[0].split("/")[0]]
        phieu[max(so, key=len) if so else m[0]] += 12
    tt = {"ma": None, "loai": None, "nam": None, "so": None}
    if phieu:
        # bản có cơ quan ban hành (…/BXD) thắng bản viết thiếu cùng số, cùng năm
        ma = phieu.most_common(1)[0][0]
        ma = max((k for k in phieu if k.split("/")[0] == ma.split("/")[0]), key=lambda k: ("/" in k, phieu[k]))
        _, loai, so, nam = tim_ma(ma.replace("(", "").replace(")", ""))[0]
        tt.update(ma=ma, loai=loai, nam=nam, so=so)
    if re.search(r"nfpa", ten_file, re.I):
        m = re.search(r"nfpa\D{0,3}(\d{1,4})\D.*?((?:19|20)\d\d)", ten_file, re.I)
        if m:
            tt.update(ma=f"NFPA {m[1]} ({m[2]})", loai="NFPA", nam=int(m[2]), so=m[1])
    dau_cd = chuan(dau[:2500])
    sua = re.search(r"S[ỬỦU]A\s+Đ[ỔÔO]I\s+0?(\d)\s*:\s*(20\d\d)\s+(QCVN\s*\d+\s*:\s*\d{4}\s*/\s*\w+)", dau[:1500], re.I)
    if sua and re.search(r"chi bao gom noi dung sua doi", dau_cd):
        ma_goc = tim_ma(sua[3])[0]
        tt.update(ma=f"Sửa đổi {sua[1]}:{sua[2]} {ma_goc[0]}", loai="QCVN", nam=int(sua[2]), so=ma_goc[2], sua_cho=ma_goc[0])
    so_tt = re.search(r"S[ốổo]\s*:?\s*(\d+)?\s*/\s*(20\d\d)\s*/\s*(TT-\w+)(?:\s+(\d+)\b)?", dau[:900])
    if so_tt and len(sach) <= 4 and (so_tt[1] or so_tt[4]):     # số ký tay có thể nằm sau: "Số: /2026/TT-BXD 31"
        so = so_tt[1] or so_tt[4]
        tt.update(ma=f"Thông tư {so}/{so_tt[2]}/{so_tt[3]}", loai="Thông tư", nam=int(so_tt[2]), so=so)
    hn = re.search(r"VĂN BẢN HỢP NHẤT", dau[:300])
    if hn and tt["ma"]:
        so_hn = re.search(r"(\d+/20\d\d/VBHN-[\w-]+)", dau[:600])
        tt.update(hop_nhat=True, ma_goc=tt["ma"], ma=f"{tt['ma']} (hợp nhất{' ' + so_hn[1] if so_hn else ''})")
    tt["du_thao"] = bool(re.search(r"du thao", chuan(ten_file)) or re.search(r"Thông tư số\s*[….\s]{2,}/", dau))
    tt["ten"] = _tim_ten(sach, tt["loai"]) or re.sub(r"\.pdf$", "", ten_file, flags=re.I)
    return tt


def _tim_ten(sach, loai):
    """Tên tài liệu: các dòng viết hoa liền nhau sau dòng TIÊU CHUẨN/QUY CHUẨN hoặc dòng mã."""
    for t in sach[:6]:
        ds = [d[6].strip() for d in t["dong"][:40]]
        for i, s in enumerate(ds):
            k = chuan(s)
            if not (re.search(r"quy chuan ky thuat quoc gia$", k) or tim_ma(s) or k.startswith("tieu chuan quoc gia") or "xuat ban lan" in k):
                continue
            gom = []
            for x in ds[i + 1:i + 9]:
                ch = [c for c in x if c.isalpha()]
                k2 = chuan(x)
                if tim_ma(x) or "xuat ban lan" in k2 or k2 in ("muc luc", "loi noi dau") or k2.startswith(("ha noi", "iso ")):
                    if gom:
                        break
                    continue
                if gom and re.search(r"NATIONAL|TECHNICAL|REGULATION", x):
                    break
                if len(ch) > 5 and sum(c.isupper() for c in ch) > 0.8 * len(ch) and not re.search("cong hoa xa hoi|bo truong|thu truong|cong bao", k2):
                    gom.append(x)
                elif gom:
                    break
            ten = re.sub(r"\s+", " ", " ".join(gom)).strip(" -–:")
            if len(ten) > 12 and chuan(ten) != "quy chuan ky thuat quoc gia":
                return ten
    if loai == "NFPA":
        for t in sach[:6]:
            for i, d in enumerate(t["dong"]):
                if re.search(r"Standard\s+for", d[6]):
                    return re.sub(r"\s+", " ", d[6] + " " + (t["dong"][i + 1][6] if i + 1 < len(t["dong"]) else ""))[:120]
    return None


# ---------------------------------------------------------------- chia đoạn
_DIEU = re.compile(r"^[“\"'‘*•\-\s]{0,3}(?:Điều\s+)?(\d{1,2}(?:\.\d{1,3}){0,5})(\.?)\*?(?:\s+(.*))?$")
_DIEU_LUAT = re.compile(r"^[“\"'\s]{0,2}[ĐD]i[ềêe]u\s+(\d{1,3})\s*[.:]\s*(.*)$")
_PL = re.compile(r"^(?:Phụ\s*lục|PHỤ\s*LỤC|Phu lục|PHU LUC|PHỤ LUC|Annex|ANNEX)\s+([A-ZĐ]|\d{1,2})(?:\s*$|\s*[\.\(:–-].*|\s+[A-ZĐ].*)")
_PL_DIEU = re.compile(r"^[“\"']?([A-Z])\.?(\d{1,2}(?:\.\d{1,3}){0,5})\.?\*?(?:\s+(.*))?$")
_CHUONG = re.compile(r"^(?:Chương|CHƯƠNG|Chapter|CHAPTER)\s+([IVXLC]+|\d{1,2})\b[.:]?\s*(.*)$")
_BANG = re.compile(r"^[“\"']?(?:Bảng|BẢNG|Bang|TABLE|Table)\s*((?:[A-Z]\s?[.\-]?\s?)?\d{1,3}(?:[.\-]\d{1,3}){0,5}[a-z]?)\b\s*(.*)$")


def _tieu_de_ok(s):
    if re.match(r"\(?(?:được )?bãi bỏ", s or "", re.I):
        return True
    s = (s or "").lstrip("“\"'(*[ ")
    return bool(s) and (s[0].isupper() or s[0] in "∆")


def _ke_tiep(cu, moi, rong):
    """Số điều `moi` có nối tiếp hợp lý sau `cu` không? rong = số bậc được phép nhảy (OCR có thể mất dòng)."""
    if not cu:
        return all(x <= 2 for x in moi)
    if len(moi) > len(cu) and moi[:len(cu)] == cu:
        return moi[len(cu)] <= rong and all(x <= 2 for x in moi[len(cu) + 1:])
    for p in range(min(len(cu), len(moi))):
        if cu[p] != moi[p]:
            return 0 < moi[p] - cu[p] <= rong and all(x <= 2 for x in moi[p + 1:])
    return False


_MUC_CHUAN = re.compile(r"(?:pham vi (?:ap dung|dieu chinh)|tai lieu vien dan|thuat ngu|quy dinh chung|yeu cau|ky hieu)")


def _sua_so_ocr(s, cu, co_sau=lambda c: False):
    """OCR hay làm mất dấu chấm trong số điều ("14.13", "317", "31 24") hoặc đọc ".1"/"." thành "4" ("341", "144.18").
    Chỉ sửa khi chuỗi chữ số trùng đúng một số điều được phép đứng ngay sau `cu`, hoặc khi điều liền sau (co_sau)
    xác nhận đây phải là số kế tiếp ("3.3" giữa 3.8 và 3.10 là 3.9). -> (số đúng, phần sau) hoặc None."""
    m = re.match(r"^(\d(?:[\d.,]| (?=\d)){0,14})(?:\s+(\D.*))?$", s)
    if not m or not cu or (m[2] and not _tieu_de_ok(m[2])):
        return None
    goc = m[1].strip(" .")
    so = re.sub(r"\D", "", goc)
    ke = [cu[:k] + (cu[k] + 1,) for k in range(len(cu) - 1, -1, -1)] + [cu + (1,), cu + (1, 1)]
    xa = [cu[:k] + (cu[k] + 2,) for k in range(len(cu) - 1, 0, -1)]
    if len(so) < 2 or goc in {".".join(map(str, c)) for c in ke + xa}:
        return None
    for nhom in (ke, xa):
        hop = {c for c in nhom if len(c) > 1 and "".join(map(str, c)) == so}
        if len(hop) == 1:
            return hop.pop(), m[2]
    hop = set()
    for c in ke:
        d = ".".join(map(str, c))
        bien = {d[:i] + "4" + d[i + n:] for x, n in ((".1", 2), (".", 1)) for i in range(len(d)) if d.startswith(x, i)}
        if len(c) > 2 and so in {re.sub(r"\D", "", b) for b in bien}:
            hop.add(c)
    if len(hop) == 1:
        return hop.pop(), m[2]
    if len(cu) > 1 and re.search(r"[.,]", goc) and goc[0] == str(cu[0])[0]:
        e = cu[:-1] + (cu[-1] + 1,)
        if co_sau(cu[:-1] + (cu[-1] + 2,)) and not co_sau(e) and SequenceMatcher(None, so, "".join(map(str, e))).ratio() >= 0.5:
            return e, m[2]
    return None


def _vung_muc_luc(ds):
    """Chỉ số các dòng thuộc mục lục. ds: [(trang, dòng)]"""
    bo = set()
    sach = lambda s: re.sub(r"\s\d{1,3}$", "", chuan(re.sub(r"[.…·_\s]{4,}\d*\s*$", "", s)))
    for i, (tr, d) in enumerate(ds):
        k = chuan(d[6])
        if k not in ("muc luc", "contents", "muc luc trang", "trang muc luc") and not (k.startswith("muc luc") and len(k) < 14):
            continue
        dau = [(j, sach(ds[j][1][6])) for j in range(i + 1, min(i + 12, len(ds)))]
        dau = [(j, s) for j, s in dau if len(s) > 6 and not s.startswith("trang")][:4]
        het = None
        for j0, s0 in dau:
            for j in range(j0 + 3, len(ds)):
                if ds[j][0] - tr > 14:
                    break
                s = sach(ds[j][1][6])
                if s == s0 or (abs(len(s) - len(s0)) < 4 and s[:3] == s0[:3] and SequenceMatcher(None, s, s0).ratio() > 0.87):
                    het = j
                    break
            if het:
                break
        if het is None and tr > 0.85 * ds[-1][0]:
            het = len(ds)
        if het:
            # Ba dòng văn xuôi liền nhau là đã hết mục lục (lời nói đầu, điều 1...): không được bỏ
            van = lambda j: len(ds[j][1][6]) > 55 and not re.search(r"\d\s*$|[.…]{4}", ds[j][1][6]) \
                and not re.match(r"(?:Phụ lục|PHỤ LỤC|Annex|Bảng|Hình|[A-Z]?\.?\d+(?:\.\d+)*\.?\s{2,})", ds[j][1][6])
            for j in range(i + 1, het - 2):
                if van(j) and van(j + 1) and van(j + 2):
                    het = j
                    break
            bo.update(range(i, het))
    for i, (tr, d) in enumerate(ds):            # dòng dẫn chấm của mục lục nằm ngoài vùng trên (OCR đọc dãy chấm lẫn chữ rác)
        if re.search(r"[.…]{6,}\s*\d{0,3}\s*$", d[6]) or (tr <= 12 and re.match(r"\d", d[6]) and re.search(r"[.…]{8,}", d[6])):
            bo.add(i)
    return bo


def chia(sach, tt):
    ds = [(i + 1, d) for i, t in enumerate(sach) for d in t["dong"]]
    muc_luc = _vung_muc_luc(ds)
    # Quy chuẩn nhiều phần trong một file (QCVN 07-1 ... 07-10): số điều lặp lại theo phần
    ma_trang, truoc = [], None
    nhieu = Counter(x[0] for t in sach for x in tim_ma(t["dau"])[:1])
    phan_con = {m for m, v in nhieu.items() if v >= 2 and re.match(r"QCVN \d+-\d", m)}
    for t in sach:
        x = [m[0] for m in tim_ma(t["dau"]) if m[0] in phan_con]
        truoc = x[0] if x and len(phan_con) > 1 else truoc
        ma_trang.append(truoc)
    dam_dung = sum(1 for _, d in ds if d[5]) > 15
    sua_doi = bool(tt.get("sua_cho"))
    nut, cu, phan, phan_luc, ma_phan, luat = [], (), "", None, None, False
    tieu_de = {}                                # số điều -> tiêu đề, để dựng đường mục

    def mo_nut(loai, dieu, td, tr, d):
        nut.append({"loai": loai, "phan": phan, "dieu": dieu, "tieu_de": (td or "").strip(" .:-–"), "dong": [], "trang": [],
                    "cho_tieu_de": loai in ("dieu", "phu_luc") and not td, "gach": False})
        nut[-1]["dong"].append(d)
        nut[-1]["trang"].append(tr)

    mo_nut("mo_dau", None, "Phần đầu tài liệu", 1, None)
    for i, (tr, d) in enumerate(ds):
        if i in muc_luc:
            continue
        s, o = d[6].strip(), d[7] if len(d) > 7 else None
        gach = s.startswith("⟦") and s.endswith("⟧") and "⟦" not in s[1:]
        if gach:
            s = s[1:-1].strip()
            if o:
                o = [[x, t.strip("⟦⟧")] for x, t in o]
        s = re.sub(r"^([“\"']?[A-Z]?\.?\d+(?:\.\d+)*\.?)\s*\[\^\d+\]\s*", r"\1 ", s).strip()      # "1.1.4 [^8] Quy chuẩn này..."
        s_truoc = ds[i - 1][1][6].strip() if i else ""
        do_dang = len(s_truoc) > 60 and not re.search(r"[.;:!?”\"⟧)]$", s_truoc)      # dòng trên chưa hết câu
        ocr = sach[tr - 1]["kieu"] != "chu"
        rong = 6 if ocr else 4
        if ocr and o and len(o) > 1 and o[-1][0] > 0.85 * sach[tr - 1]["rong"] and len(o[-1][1]) <= 2:   # vết bẩn ở lề phải
            o = o[:-1]
            s = "   ".join(t for _, t in o).strip()
        if ma_trang[tr - 1] != ma_phan:
            ma_phan, cu, phan_luc, tieu_de, luat = ma_trang[tr - 1], (), None, {}, False
            phan = ma_phan or ""
            mo_nut("mo_dau", None, ma_phan, tr, d)
            continue
        it_cot = o is None or len(o) == 1 or (len(o) == 2 and re.fullmatch(r"[\W]?(?:Điều )?[A-Z]?[\d.]+\*?", o[0][1]))
        m = _PL.match(s)
        if m and len(s) < 160 and it_cot and not re.search(r"[;,]$", s) \
                and not do_dang and not re.search(r"lục \w\.$", s, re.I):
            khac = phan_luc != m[1]
            if khac or not nut[-1]["dieu"] or len(s) < 14:
                phan_luc, cu, luat = m[1], (), False
                if khac:
                    phan = (ma_phan + ", " if ma_phan else "") + f"Phụ lục {m[1]}"
                    td = re.sub(r"^\S+\s*\S*\s+\S+\s*(\(.*?\))?\s*[.:–-]?\s*", "", s) if len(s) > 14 else ""
                    tieu_de = {}
                    mo_nut("phu_luc", None, td, tr, d)
                    continue
        m = _CHUONG.match(s)
        if m and it_cot and len(s) < 160 and (not m[2] or m[2][:1].isupper()):
            so = m[1]
            if so.isdigit() and (not cu or int(so) != cu[0]):
                cu, phan_luc = (int(so),), None
                phan = ma_phan or ""
                tieu_de[so] = m[2]
                mo_nut("dieu", so, m[2], tr, d)
                continue
            if not so.isdigit():
                phan = (ma_phan + ", " if ma_phan else "") + f"Chương {so}"
                mo_nut("chuong", None, m[2], tr, d)
                continue
        m = _DIEU_LUAT.match(s)
        if m and it_cot and not cu and phan_luc is None and _tieu_de_ok(m[2]):
            luat = True
            phan = "Văn bản ban hành" if (tt["loai"] or "") != "Thông tư" else ""
            mo_nut("dieu", f"Điều {m[1]}", m[2][:90], tr, d)
            continue
        m = _BANG.match(s)
        if m and len(s) < 260 and not re.match(r"(?:và|hoặc|của|này|thì|với|cho|trong|đối|được|để|theo|có|[,;.]\s*[a-zà-ỹ])", m[2] or "") \
                and (m[2] == "" or not m[2][0].islower()):
            so = re.sub(r"\s", "", m[1])
            truoc_bang = nut[-1]
            if truoc_bang["loai"] == "bang" and truoc_bang["so_bang"] == so:       # "Bảng 1 (tiếp theo)"
                truoc_bang["dong"].append(d)
                truoc_bang["trang"].append(tr)
                continue
            dieu_cha = truoc_bang["dieu"]
            mo_nut("bang", dieu_cha, m[2], tr, d)
            nut[-1]["so_bang"] = so
            nut[-1]["tieu_de"] = f"Bảng {so}" + (f" - {nut[-1]['tieu_de']}" if nut[-1]["tieu_de"] else "")
            continue
        if phan_luc and it_cot:
            if ocr and cu and not do_dang and re.match(rf"{phan_luc}\.?\s?\d", s):      # "H.1.12" là H.1.1.2
                than = re.sub(rf"^{phan_luc}\.?\s?", "", s)
                dau_sau = [re.sub(rf"^{phan_luc}\.?\s?", "", ds[j][1][6].strip()) for j in range(i + 1, min(i + 46, len(ds)))
                           if ds[j][1][6].strip().startswith(phan_luc)]
                sua = _sua_so_ocr(than, cu, lambda c: any(re.match(re.escape(".".join(map(str, c))) + r"(?![\d.]*\d)", x) for x in dau_sau))
                if sua and sua[1]:
                    so_dung = f"{phan_luc}." + ".".join(map(str, sua[0]))
                    d = d[:6] + [f"{so_dung} [số điều suy theo thứ tự, OCR đọc là '{s[:len(s) - len(sua[1])].strip()}'] {sua[1]}"]
                    s = f"{so_dung} {sua[1]}"
            m = _PL_DIEU.match(s)
            if m and m[1] == phan_luc and (_tieu_de_ok(m[3]) or (m[3] is None and not do_dang and not s.endswith("."))):
                moi = tuple(int(x) for x in m[2].split("."))
                if _ke_tiep(cu, moi, rong + 4) or (moi == cu and nut[-1]["gach"] and not gach):
                    cu = moi
                    so = f"{m[1]}.{m[2]}"
                    tieu_de[so] = (m[3] or "")
                    mo_nut("dieu", so, m[3], tr, d)
                    nut[-1]["gach"] = gach
                    continue
        elif it_cot and not phan_luc:
            dau_sau = [ds[j][1][6].strip() for j in range(i + 1, min(i + 70, len(ds)))] if ocr and re.match(r"\d", s) else []
            co_sau = lambda c: any(re.match(re.escape(".".join(map(str, c))) + r"(?![\d.]*\d)", x) for x in dau_sau[:45])
            sua = _sua_so_ocr(s, cu, co_sau) if ocr and not do_dang else None
            if sua and not sua[1]:                  # số đứng một mình: dòng sau phải là tiêu đề, tránh nhầm ô số của bảng
                s_sau = ds[i + 1][1][6].strip() if i + 1 < len(ds) else ""
                if not (_tieu_de_ok(s_sau) and sum(c.isalpha() for c in s_sau) > 3):
                    sua = None
            if sua:
                so_dung = ".".join(map(str, sua[0]))
                d = d[:6] + [f"{so_dung} [số điều suy theo thứ tự, OCR đọc là '{s[:len(s) - len(sua[1] or '')].strip()}'] {sua[1] or ''}".strip()]
                s = f"{so_dung} {sua[1] or ''}".strip()
            m = _DIEU.match(s)
            moi = tuple(int(x) for x in m[1].split(".")) if m else ()
            if ocr and tr <= 15 and cu and cu[0] > 1 and moi in ((1,), (1, 1)) and chuan(m[3] or "").startswith("pham vi"):
                for n in nut:                       # mục lục đọc lẫn chữ rác đã bị coi là điều: bắt đầu lại từ điều 1
                    if n["loai"] == "dieu" and not n["dieu"].startswith("Điều"):
                        n["loai"] = "muc_luc"
                cu = ()
            if ocr and len(moi) > 1 and len(cu) > 1 and moi[0] != cu[0]:      # "6.1.1" do đọc sai 5.1.1: chương cũ còn tiếp thì bỏ qua
                dem = Counter(x.split(".")[0] for x in dau_sau if re.match(r"\d{1,2}\.\d", x))
                if dem[str(cu[0])] > dem[str(moi[0])]:
                    m, moi = None, ()
            dung_ke = bool(cu) and len(moi) > 1 and moi in (cu[:len(moi) - 1] + (cu[len(moi) - 1] + 1,) if len(moi) <= len(cu) else (), cu + (1,))
            tran = m and m[3] is None and "." in m[1] and not (do_dang or m[2])     # chỉ có số: "3.1" rồi xuống dòng
            if m and (_tieu_de_ok(m[3]) or tran or (dung_ke and not do_dang and m[3] and m[3][0].isalpha())):
                chu_hoa = [c for c in (m[3] or "") if c.isalpha()]
                hoa = len(chu_hoa) > 3 and sum(c.isupper() for c in chu_hoa) > 0.75 * len(chu_hoa)
                if len(moi) == 1:
                    ok = (0 < moi[0] - (cu[0] if cu else 0) <= 2) and len(s) < 170 and (hoa or (not luat and (d[5] or ocr or not dam_dung))) \
                        and not (nut[-1]["loai"] == "bang" and not (d[5] or hoa)) and not s.endswith((";", ","))
                    # OCR không có chữ đậm: chỉ nhận mục lớn nếu ngay sau đó có mục con hoặc đang ở chuỗi điều hợp lệ
                    if ok and ocr and not hoa:
                        sau = " ".join(ds[j][1][6][:8] for j in range(i + 1, min(i + 40, len(ds))))
                        ok = moi[0] == (cu[0] if cu else 0) + 1 and _MUC_CHUAN.match(chuan(m[3] or "")) is not None or re.search(rf"(?:^|\s){moi[0]}\.1\b", sau) is not None or (len(cu) >= 1 and moi[0] == cu[0] + 1 and len(s) < 70 and cu[0] < 4)
                else:
                    ok = _ke_tiep(cu, moi, rong) or (moi == cu and nut[-1]["gach"] and not gach) or (sua_doi and moi > cu) or \
                        (len(cu) > 1 and moi[0] == cu[0] and moi > cu and len(moi) >= 3 and moi[1] - cu[1] <= 1
                         and not (ocr and max(moi[2:]) > 15 + max(cu[2:], default=0)))
                    if luat and not cu:
                        ok = ok and moi[:2] == (1, 1)
                if ok:
                    if luat:
                        luat, phan = False, ma_phan or ""
                    if not cu and phan.startswith("Văn bản"):
                        phan = ma_phan or ""
                    cu = moi
                    tieu_de[m[1]] = (m[3] or "")
                    mo_nut("dieu", m[1], m[3], tr, d)
                    nut[-1]["gach"] = gach
                    continue
        n = nut[-1]
        if gach != n["gach"] and d[6].strip():      # đoạn bị gạch và đoạn còn dùng không được nằm chung
            mo_nut(n["loai"] if n["loai"] != "bang" else "dieu", n["dieu"], n["tieu_de"], tr, d)
            nut[-1]["gach"] = gach
            continue
        if n["cho_tieu_de"]:
            n["cho_tieu_de"] = False
            n["tieu_de"] = s[:140]
            if n["dieu"]:
                tieu_de[n["dieu"]] = s
        n["dong"].append(d)
        n["trang"].append(tr)

    return _ghep(nut, sach)


def _ghep(nut, sach):
    kq, td = [], {}
    for n in nut:
        dong = [(t, d) for t, d in zip(n["trang"], n["dong"]) if d is not None]
        if not dong:
            continue
        if n["loai"] == "dieu":
            td[(n["phan"], n["dieu"])] = n["tieu_de"][:90]
        duong = [n["phan"]] if n["phan"] else []
        if n["dieu"]:
            p = n["dieu"].split(".")
            for k in range(1, len(p) + (n["loai"] == "bang")):
                so = ".".join(p[:k])
                if td.get((n["phan"], so)):
                    duong.append(f"{so} {td[(n['phan'], so)][:70].strip('⟦⟧ ')}")
        # Bảng kết thúc khi có đoạn văn dài sau nó: phần "CHÚ THÍCH" vẫn thuộc bảng
        khoi, dai, gioi = [[]], 0, DAI_BANG if n["loai"] == "bang" else DAI_DOAN
        for k, (t, d) in enumerate(dong):
            s = _dong_chu(d)
            s = s.replace("⟦", "").replace("⟧", "") if n["gach"] else re.sub("⟦(.*?)⟧", r"[đã gạch bỏ: \1]", s)
            het_cau = khoi[-1] and re.search(r"[.;:]\s*$", khoi[-1][-1][1])
            if khoi[-1] and (dai > 1.35 * gioi or (dai > gioi and het_cau)):
                khoi.append([])
                dai = 0
            khoi[-1].append((t, s))
            dai += len(re.sub(r"\s+", " ", s)) + 1
        if len(khoi) > 1 and sum(len(s) for _, s in khoi[-1]) < 250:
            du = khoi.pop()
            khoi[-1] += du
        dau_bang = "\n".join(s for _, s in khoi[0][:7]) if n["loai"] == "bang" else ""
        for k, kh in enumerate(khoi):
            chu = "\n".join(s for _, s in kh)
            if k:
                nhan = n["tieu_de"] if n["loai"] == "bang" else f"{n['dieu'] or n['phan'] or 'Phần đầu'} {n['tieu_de'][:80]}"
                chu = f"[{nhan} – phần {k + 1}/{len(khoi)}]\n" + (f"(đầu bảng, lặp lại)\n{dau_bang}\n(…)\n" if dau_bang else "") + chu
            t0, t1 = kh[0][0], kh[-1][0]
            kq.append({"loai": "gach_bo" if n["gach"] else n["loai"], "phan": n["phan"], "dieu": n["dieu"], "tieu_de": n["tieu_de"][:200],
                       "duong_muc": " > ".join(duong), "trang_dau": t0, "trang_cuoi": t1,
                       "ocr": int(any(sach[t - 1]["kieu"] != "chu" for t in range(t0, t1 + 1))), "chu": chu})
    # Mục lục không có tiêu đề "Mục lục": điều chỉ có một dòng mà về sau xuất hiện lại cùng số
    sau = {}
    for i, x in enumerate(kq):
        if x["loai"] == "dieu":
            sau[(x["phan"], x["dieu"])] = i
    for i, x in enumerate(kq):
        if x["loai"] == "dieu" and sau[(x["phan"], x["dieu"])] > i and len(x["chu"]) < 160 and "– phần" not in x["chu"]:
            x["loai"] = "muc_luc"
    return kq


# ---------------------------------------------------------------- quan hệ thay thế ghi trong văn bản
def tim_thay_the(sach, ma):
    """[(mã thay, mã bị thay, trang, câu trích)] – chỉ lấy câu văn bản tự ghi, không suy đoán."""
    kq = []
    for i, t in enumerate(sach[:14]):
        s = re.sub(r"\s+", " ", " ".join(d[6] for d in t["dong"]) + " " + (" ".join(d[6] for d in sach[i + 1]["dong"][:4]) if i + 1 < len(sach) else ""))
        for m in re.finditer(r"thay th[ếểề](?: cho)?\s+", s, re.I):
            doan = s[m.end():m.end() + 260]
            cum = re.match(r"((?:" + _MA.pattern + r"[\s,;]*(?:và\s+)?)+)", doan)
            bi = [x[0] for x in tim_ma(cum[1])] if cum else []
            if not bi and re.match(r"Thông tư", doan):
                k = re.search(r"ban hành (?:kèm theo )?(?:Quy chuẩn[^.]{0,60})?(" + _MA.pattern + ")", doan)
                bi = [x[0] for x in tim_ma(k[1])] if k else []
            truoc = tim_ma(s[max(0, m.start() - 45):m.start()])
            thay = truoc[-1][0] if truoc else ma
            for b in bi:
                if b.split("/")[0] != thay.split("/")[0]:
                    kq.append((thay, b, i + 1, s[max(0, m.start() - 60):m.end() + 130].strip()))
    return kq


def tim_hieu_luc(sach):
    """Ngày có hiệu lực mà chính văn bản ban hành ghi (nếu có trong file)."""
    s = re.sub(r"\s+", " ", " ".join(d[6] for t in sach[:3] for d in t["dong"]))
    m = re.search(r"Thông tư này có hiệu lực (?:thi hành )?(?:kể )?từ ngày\s*(\d{1,2})\s*(?:/|tháng)\s*(\d{1,2})\s*(?:/|năm)\s*(\d{4})", s, re.I)
    return f"{int(m[3]):04d}-{int(m[2]):02d}-{int(m[1]):02d}" if m else None
