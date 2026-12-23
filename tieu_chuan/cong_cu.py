# -*- coding: utf-8 -*-
"""Phần xử lý của 5 công cụ MCP tra cứu tiêu chuẩn. Trả về chữ đã kèm trích dẫn: tài liệu, điều khoản, trang."""
import gc
import importlib.util
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import chi_muc, kho
from . import chia_doan as cd

NHAC = ("Chỉ dùng số liệu có trong đoạn trích; khi trả lời phải ghi tên tài liệu, điều khoản, trang và trạng thái hiệu lực. "
        "Đoạn trích không quy định thì nói rõ là tài liệu không quy định, không suy diễn.")
AN_BANG = "(Đã ẩn chữ OCR của bảng này vì hay sai số, mất hàng. Đọc số trên ẢNH TRANG GỐC{}.)"
KHONG_CO = "KHÔNG TÌM THẤY quy định trong kho. Không được tự đưa ra thông số; hãy báo người dùng là tài liệu trong kho không quy định hoặc chưa có tài liệu."


_CONG_THUC = re.compile("[\uf8e0-\uf8ff]|công thức|phương trình|biểu thức|equation|formula|^\\s*\\S{1,14}\\s*=\\s*\\S", re.I | re.M)


class LoiTraCuu(Exception):
    pass


class KhoTieuChuan:
    NGHI_GIAY = 600

    def __init__(self):
        self.ch = kho.cau_hinh()
        self.tk = chi_muc.TimKiem(self.ch)
        self.khoa = threading.Lock()
        self.quet_luc = 0.0
        self.ct = None
        self.hen = None

    def _hen_giai_phong(self):
        """Mô hình tìm kiếm chiếm khoảng 400 MB: chỉ nạp khi tra cứu, nghỉ NGHI_GIAY thì trả bộ nhớ. Gọi khi đang giữ khóa."""
        if self.hen:
            self.hen.cancel()
        self.hen = threading.Timer(self.NGHI_GIAY, self.giai_phong)
        self.hen.daemon = True
        self.hen.start()

    def giai_phong(self):
        with self.khoa:
            if self.hen and self.hen is not threading.current_thread() and isinstance(threading.current_thread(), threading.Timer):
                return                                  # vừa có câu tra mới đặt hẹn khác
            self.tk.giai_phong()
        gc.collect()

    # ------------------------------------------------------------ nền
    def _mo(self):
        if not self.ch["chi_muc"].exists():
            q = self.kiem_thay_doi(ngay=True)
            if q and q.get("loi"):
                raise LoiTraCuu(q["loi"])
            raise LoiTraCuu("Kho tiêu chuẩn chưa được lập chỉ mục; đã khởi động lập chỉ mục ở nền. Dùng reindex_standards để xem tiến độ.")
        return kho.mo(self.ch["chi_muc"], chi_doc=True)

    def dang_chay(self):
        """Khóa file cho biết có tiến trình lập chỉ mục nào đang chạy không, kể cả do máy chủ khác mở."""
        import msvcrt
        if self.ct and self.ct.poll() is None:
            return True
        p = Path(str(self.ch["chi_muc"]) + ".khoa")
        if not p.exists():
            return False
        try:
            with open(p, "r+") as f:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            return False
        except OSError:
            return True

    def chay_nen(self, *them):
        if self.dang_chay():
            return False
        self.ch["chi_muc"].parent.mkdir(parents=True, exist_ok=True)
        with open(self.ch["chi_muc"].parent / "lap_chi_muc.log", "w", encoding="utf-8") as f:
            self.ct = subprocess.Popen([sys.executable, str(kho.GOC / "lap_chi_muc.py"), *them], stdin=subprocess.DEVNULL, stdout=f, stderr=f,
                                       cwd=str(kho.GOC), creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        return True

    def _cap_nhat_hieu_luc(self):
        """Người phụ trách vừa sửa hieu_luc.json thì tính lại trạng thái (không cần có PDF). -> chuỗi lỗi hoặc None"""
        hl = self.ch["hieu_luc"]
        if not hl.exists() or not self.ch["chi_muc"].exists() or self.dang_chay():
            return None
        c = kho.mo(self.ch["chi_muc"], chi_doc=True)
        try:
            if str(hl.stat().st_mtime_ns) == (c.execute("SELECT gia_tri FROM thong_tin WHERE khoa='hieu_luc_sua'").fetchone() or [""])[0]:
                return None
        finally:
            c.close()
        g = kho.mo(self.ch["chi_muc"])
        try:
            loi = chi_muc.trang_thai(g, self.ch)
            g.execute("INSERT OR REPLACE INTO thong_tin VALUES('hieu_luc_sua',?)", (str(hl.stat().st_mtime_ns),))
            g.commit()
        finally:
            g.close()
        return loi

    def kiem_thay_doi(self, ngay=False):
        """So thư mục PDF với kho (chỉ xem kích thước, giờ sửa). Có thay đổi thì cập nhật ở nền."""
        if not ngay and time.time() - self.quet_luc < 60:
            return None
        self.quet_luc = time.time()
        loi = self._cap_nhat_hieu_luc()
        if loi:
            return {"loi": loi}
        if not self.ch["thu_muc_pdf"].is_dir():
            if self.ch["chi_muc"].exists():
                return {"loi": "Máy này dùng kho đã lập sẵn, không có thư mục PDF gốc: tra cứu được nhưng không xem được ảnh trang và không tự cập nhật tài liệu."}
            return {"loi": f"Chưa khai báo thư mục PDF tiêu chuẩn (không thấy {self.ch['thu_muc_pdf']}); sửa mục tieu_chuan trong cau_hinh.json."}
        if importlib.util.find_spec("pymupdf") is None:
            return {"loi": "Môi trường Python chưa có PyMuPDF nên không cập nhật được kho; cài requirements_tieu_chuan.txt."}
        if not self.ch["chi_muc"].exists():
            self.chay_nen()
            return {"moi": ["(lập kho lần đầu)"], "doi": [], "mat": []}
        c = kho.mo(self.ch["chi_muc"], chi_doc=True)
        try:
            q = kho.quet(c, self.ch["thu_muc_pdf"], ghi=False)
            chua = c.execute("SELECT count(DISTINCT p.bam) FROM tep p LEFT JOIN tai_lieu t ON t.bam=p.bam WHERE p.con_ton_tai=1 AND t.id IS NULL").fetchone()[0]
        except FileNotFoundError as e:
            return {"loi": str(e)}
        finally:
            c.close()
        if q["moi"] or q["doi"] or q["mat"] or (chua and not self.dang_chay()):
            self.chay_nen()
            return q
        return None

    def _ghi_chu_nen(self):
        q = self.kiem_thay_doi()
        if q and q.get("loi"):
            return f"\n[Kho] {q['loi']}"
        if self.dang_chay():
            return "\n[Kho] Đang cập nhật chỉ mục ở nền: kết quả có thể CHƯA gồm tài liệu mới. Xem reindex_standards."
        return ""

    # ------------------------------------------------------------ trình bày
    @staticmethod
    def _so_in(c, tl, tr):
        r = c.execute("SELECT so_in FROM trang WHERE tai_lieu=? AND trang=?", (tl, tr)).fetchone()
        return r[0] if r and r[0] and r[0] != str(tr) else None

    def _trich_dan(self, c, t, x, tr0=None, tr1=None):
        a, b = tr0 or x["trang_dau"], tr1 or x["trang_cuoi"]
        si = self._so_in(c, t["id"], a)
        noi = []
        if x["phan"] and not (x["dieu"] or "").startswith("Điều"):
            noi.append(x["phan"])
        if x["loai"] == "bang":
            noi.append(re.match(r"Bảng \S+", x["tieu_de"])[0])
        if x["dieu"]:
            noi.append(x["dieu"] if x["dieu"].startswith("Điều") else ("thuộc " if x["loai"] == "bang" else "") + f"Điều {x['dieu']}")
        return f"[{t['ma']} – {t['ten'][:110]}; {', '.join(noi) or 'phần đầu'}; trang {a}{'-' + str(b) if b != a else ''} của PDF" + (f" (số in {si})" if si else "") + "]"

    @staticmethod
    def _ve_trang(c, t, trang, dpi=110, scan=False):
        """Ảnh xám của trang PDF gốc (PNG; trang scan dùng JPEG cho nhẹ); None nếu máy không có file gốc."""
        import pymupdf
        p = c.execute("SELECT duong_dan FROM tep WHERE bam=? AND con_ton_tai=1", (t["bam"],)).fetchone()
        if not p or not Path(p[0]).is_file():
            return None
        with pymupdf.open(p[0]) as d:
            pg = d[trang - 1]
            dpi = min(dpi, int(1500 * 72 / max(pg.rect.width, pg.rect.height)))
            px = pg.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            return px.tobytes("jpeg", jpg_quality=70) if scan else px.tobytes("png")

    def _kem_anh(self, c, t, ds_trang, anh, toi_da):
        """Thêm ảnh trang vào danh sách anh (tối đa toi_da ảnh, 650 KB). -> các trang đã kèm"""
        da = []
        for tr in ds_trang:
            if anh is None or len(anh) >= toi_da:
                break
            a = self._ve_trang(c, t, tr, 130, True)
            if a is None or sum(map(len, anh)) + len(a) > 650_000:
                break
            anh.append(a)
            da.append(tr)
        return da

    @staticmethod
    def _canh_bao(t, x, gon=False):
        s = f"Hiệu lực: {chi_muc.NHAN[t['trang_thai']]}" + (" – căn cứ như kết quả trên" if gon and t["can_cu"] else f" – {t['can_cu']}" if t["can_cu"] else "")
        if x["loai"] == "gach_bo":
            s += "\n!! NỘI DUNG NÀY ĐÃ BỊ GẠCH BỎ trong tài liệu, không áp dụng."
        if x["ocr"] and x["loai"] == "bang":
            return s + "\nBẢNG TỪ OCR: chỉ được lấy số liệu trên ảnh trang gốc."
        elif x["ocr"]:
            s += "\nOCR: chữ và số có thể nhận sai, đối chiếu ảnh trang bằng get_pdf_page trước khi dùng số liệu."
        elif x["loai"] == "bang":
            s += "\nBảng: ô gộp có thể xếp lệch hàng, đối chiếu ảnh trang bằng get_pdf_page trước khi dùng số liệu."
        if _CONG_THUC.search(x["chu"]):
            s += ("\nCÔNG THỨC: phân số, căn, số mũ, chỉ số thường bị vỡ khi trích thành chữ (dấu căn có thể hiện là 'đã gạch bỏ'). "
                  "Không dùng công thức từ chữ dưới đây; phải đọc trên ảnh trang bằng get_pdf_page.")
        return s

    # ------------------------------------------------------------ công cụ
    def tim(self, cau, tai_lieu="", gom_cu=False, so=8, anh=None):
        """anh: danh sách để nhận PNG trang gốc khi kết quả đầu là bảng trên trang scan."""
        nen = self._ghi_chu_nen()
        c = self._mo()
        try:
            with self.khoa:
                try:
                    kq, tt = self.tk.tim(c, cau, tai_lieu or None, gom_cu, so)
                finally:
                    self._hen_giai_phong()
            if tt.get("loi"):
                raise LoiTraCuu(tt["loi"] + nen)
            ra = []
            if not kq:
                ra.append(KHONG_CO)
            else:
                manh = max(x["tin"] for x in kq)
                if manh < 0.55:
                    ra.append("KHỚP YẾU: không đoạn nào chứa đủ ý của câu hỏi. Rất có thể kho KHÔNG quy định nội dung này; không suy diễn từ các đoạn dưới đây.")
                con, da_neu = 9000, set()
                for i, x in enumerate(kq, 1):
                    chu = x["chu"]
                    if x["ocr"] and x["loai"] == "bang":
                        co = self._kem_anh(c, x["tl"], [x["trang_dau"]], anh, 1) if i <= 3 else []
                        chu = x["tieu_de"] + "\n" + AN_BANG.format(f": ảnh trang {co[0]} gửi kèm" if co else f": get_pdf_page trang {x['trang_dau']}")
                    gh = max(700, min(2600 if x["loai"] == "bang" else 1500, con))
                    if len(chu) > gh:
                        chu = chu[:gh] + f"\n… (còn nữa, đọc đủ bằng get_clause)"
                    con -= len(chu)
                    ra.append(f"{i}. {self._trich_dan(c, x['tl'], x)}\nMục: {x['duong_muc'] or '-'} | khớp từ {x['khop']:.0%}\n{self._canh_bao(x['tl'], x, x['tl']['id'] in da_neu)}\n{chu}")
                    da_neu.add(x["tl"]["id"])
                    if con <= 0:
                        break
                ra.append(NHAC)
            if tt["an"]:
                ra.append("Đã ẩn kết quả từ tài liệu cũ/dự thảo: " + ", ".join(tt["an"]) + " (gom_tai_lieu_cu=true để xem).")
            if not tt.get("co_embedding"):
                ra.append("(Chỉ tìm theo từ khóa: chưa có embedding.)")
            return "\n\n".join(ra) + nen
        finally:
            c.close()

    def dieu(self, tai_lieu, dieu, anh=None):
        nen = self._ghi_chu_nen()
        c = self._mo()
        try:
            ds = chi_muc.chon_tai_lieu(c, tai_lieu)
            if not ds:
                raise LoiTraCuu(f"Kho không có tài liệu khớp '{tai_lieu}'. Dùng list_standards để xem mã." + nen)
            s = re.sub(r"\s+", " ", dieu.strip()).strip(". ")
            m_phan = cd.tim_ma(tai_lieu.upper())
            for t in ds:
                r = self._tim_dieu(c, t, s, m_phan[0][0] if m_phan and "-" in m_phan[0][2] else None)
                if r:
                    break
            else:
                gan = self._gan(c, ds[0], s)
                # Bản scan: số điều có thể bị OCR đọc sai, chỉ ra trang để người dùng tự xem ảnh
                tr = self._trang_nghi(c, ds[0], s)
                gan_tr = (f"Điều này có thể nằm ở trang PDF {tr[0]}" + (f"–{tr[1]}" if tr[1] != tr[0] else "")
                          + " (số điều có thể bị OCR đọc sai): xem ảnh trang bằng get_pdf_page. ") if tr else ""
                raise LoiTraCuu(f"Không thấy '{s}' trong {', '.join(t['ma'] for t in ds[:4])}. " + gan_tr + (f"Các điều gần đó: {', '.join(gan)}. " if gan else "")
                                + "Không suy đoán nội dung; thử search_standards hoặc xem trang gốc bằng get_pdf_page." + nen)
            dong = [x for x in r if x["loai"] != "gach_bo"]
            gach = len(r) - len(dong)
            if not dong:
                dong, gach = r, 0
            ra, con, het = [], 14000, None
            tr0, tr1 = dong[0]["trang_dau"], max(x["trang_cuoi"] for x in dong)
            truoc = None
            scan = sorted({p for x in dong if x["ocr"] and x["loai"] == "bang" for p in range(x["trang_dau"], x["trang_cuoi"] + 1)})
            co_anh = self._kem_anh(c, t, scan, anh, 3)
            thieu = [p for p in scan if p not in co_anh]
            nhac_anh = ("; ".join(([f" gửi kèm (trang {', '.join(map(str, co_anh))})"] if co_anh else [])
                                  + ([f" get_pdf_page trang {', '.join(map(str, thieu))}"] if thieu else [])))
            for x in dong:
                if con <= 0:
                    het = x
                    break
                nhan = f"— trang {x['trang_dau']}" + (f", {x['phan']}" if x["phan"] and x["phan"] != dong[0]["phan"] else "")
                if nhan != truoc:
                    ra.append(nhan)
                    truoc = nhan
                if x["ocr"] and x["loai"] == "bang":
                    ra.append(x["tieu_de"] + "\n" + AN_BANG.format(":" + nhac_anh))
                    con -= len(ra[-1])
                    continue
                ra.append(re.sub(r"^\[[^\n]*– phần \d+/\d+\]\n(?:\(đầu bảng, lặp lại\)[\s\S]*?\(…\)\n)?", "", x["chu"]))
                con -= len(ra[-1])
            dau = self._trich_dan(c, t, dong[0], tr0, tr1)
            canh = self._canh_bao(t, {**dong[0], "ocr": any(x["ocr"] for x in dong), "chu": "\n".join(x["chu"] for x in dong), "loai": "bang" if any(x["loai"] == "bang" for x in dong) and dong[0]["loai"] != "gach_bo" else dong[0]["loai"]})
            duoi = [NHAC]
            if het:
                duoi.insert(0, f"(Dài quá, dừng trước Điều {het['dieu'] or het['tieu_de']}, trang {het['trang_dau']}; gọi tiếp bằng điều con.)")
            if gach:
                duoi.insert(0, f"(Đã bỏ {gach} đoạn bị gạch ngang trong PDF – nội dung cũ.)")
            khac = [k for k in ds if k["id"] != t["id"]]
            if khac:
                duoi.append("Tài liệu khác cùng khớp: " + "; ".join(f"{k['ma']} [{k['ten_file']}] ({chi_muc.NHAN[k['trang_thai']].split(' –')[0]})" for k in khac[:5]))
            return f"{dau}\nMục: {dong[0]['duong_muc'] or '-'}\n{canh}\n\n" + "\n".join(ra) + "\n\n" + "\n".join(duoi) + nen
        finally:
            c.close()

    @staticmethod
    def _tim_dieu(c, t, s, ma_phan):
        tat = [dict(x) for x in c.execute("SELECT * FROM doan WHERE tai_lieu=? AND loai<>'muc_luc' ORDER BY thu_tu", (t["id"],))]
        if ma_phan:
            loc = [x for x in tat if x["phan"].startswith(ma_phan.split("/")[0])]
            tat = loc or tat
        k = cd.chuan(s)
        m = re.match(r"^(?:bang|table)\s+(.+)$", k)
        if m:
            so = re.sub(r"[^a-z0-9]", "", m[1])
            return [x for x in tat if x["loai"] == "bang" and re.sub(r"[^a-z0-9]", "", cd.chuan(re.match(r"Bảng (\S*)", x["tieu_de"])[1])) == so]
        m = re.match(r"^(?:phu luc|annex)\s+(\w+)$", k)
        if m:
            return [x for x in tat if re.search(rf"Phụ lục {m[1]}$", x["phan"], re.I)]
        m = re.match(r"^chuong\s+(\w+)$", k)
        if m and not m[1].isdigit():
            return [x for x in tat if x["phan"].lower().endswith(f"chương {m[1]}")]
        so = re.sub(r"^(?:điều|mục|khoản|chương|điểm|section|clause)\s+", "", s, flags=re.I).strip()
        if re.match(r"^điều\s+\d+$", s, re.I):          # "Điều 2" có thể là điều của thông tư hoặc mục 2 của tiêu chuẩn
            r = [x for x in tat if x["dieu"] == f"Điều {so}"]
            if r and not any(x["dieu"] == so for x in tat):
                return r
        so = so.upper() if re.match(r"^[a-z]\.?\d", so) else so
        return [x for x in tat if x["dieu"] and (x["dieu"] == so or x["dieu"].startswith(so + "."))]

    def _trang_nghi(self, c, t, s):
        """Trang giữa điều liền trước và liền sau của điều không nhận được, chỉ với tài liệu có OCR và khi cả hai điều đó có thật."""
        m = re.fullmatch(r"((?:[A-ZĐ]\.)?(?:\d+\.)+)(\d+)", s)
        if not m or not t["trang_ocr"]:
            return None
        n = int(m[2])
        tim = lambda k: c.execute("SELECT min(trang_dau), max(trang_cuoi) FROM doan WHERE tai_lieu=? AND dieu=? AND loai='dieu'",
                                  (t["id"], f"{m[1]}{k}")).fetchone()
        truoc, sau = tim(n - 1) if n > 1 else None, tim(n + 1)
        if truoc and sau and truoc[0] and sau[0] and 0 <= sau[0] - truoc[0] <= 6:
            return truoc[0], sau[0]
        return None

    @staticmethod
    def _gan(c, t, s):
        dau = re.sub(r"[.\s]*\d+\w*$", "", re.sub(r"^\D+\s", "", s))
        r = [x[0] for x in c.execute("SELECT DISTINCT dieu FROM doan WHERE tai_lieu=? AND dieu LIKE ? AND loai='dieu' ORDER BY thu_tu LIMIT 12", (t["id"], (dau or "") + "%"))]
        return r

    def trang(self, tai_lieu, trang, dpi=110):
        """-> (chữ, PNG) của trang gốc."""
        c = self._mo()
        try:
            ds = chi_muc.chon_tai_lieu(c, tai_lieu)
            if not ds:
                raise LoiTraCuu(f"Kho không có tài liệu khớp '{tai_lieu}'. Dùng list_standards để xem mã.")
            t = ds[0]
            if not 1 <= trang <= t["so_trang"]:
                raise LoiTraCuu(f"{t['ma']} chỉ có trang 1-{t['so_trang']} (đếm theo PDF).")
            r = c.execute("SELECT * FROM trang WHERE tai_lieu=? AND trang=?", (t["id"], trang)).fetchone()
            dieu = [x[0] for x in c.execute("SELECT DISTINCT CASE loai WHEN 'bang' THEN substr(tieu_de,1,instr(tieu_de||' - ',' - ')-1) ELSE dieu END FROM doan "
                                            "WHERE tai_lieu=? AND trang_dau<=? AND trang_cuoi>=? AND loai IN('dieu','bang') ORDER BY thu_tu", (t["id"], trang, trang)) if x[0]]
            bang_scan = r["kieu"] == "ocr" and any(d.startswith("Bảng") for d in dieu)
            anh = self._ve_trang(c, t, trang, 130 if bang_scan else dpi, bang_scan)
        finally:
            c.close()
        if anh is None:
            raise LoiTraCuu(f"Không có file PDF gốc '{t['ten_file']}' trên máy này nên không xem được ảnh trang {trang}. "
                            "Chép PDF vào thư mục khai báo ở tieu_chuan.thu_muc_pdf (nội dung không đổi thì không phải OCR lại).")
        khac = [k for k in ds[1:]]
        chu = (f"[{t['ma']} – {t['ten'][:110]}; trang {trang}/{t['so_trang']} của PDF" + (f" (số in {r['so_in']})" if r["so_in"] and r["so_in"] != str(trang) else "") + "]\n"
               f"File gốc: {t['ten_file']}\nHiệu lực: {chi_muc.NHAN[t['trang_thai']]}" + (f" – {t['can_cu']}" if t["can_cu"] else "")
               + f"\nĐiều/bảng trên trang: {', '.join(dieu) or '-'}\n" + ("Chữ dưới đây từ OCR, có thể sai; bảng có thể mất ô, mất hàng: chỉ tin theo ảnh.\n" if r["kieu"] == "ocr" else "")
               + (f"Còn {len(khac)} tài liệu cùng khớp: {'; '.join(k['ten_file'] for k in khac[:4])}\n" if khac else "") + "\n" + (AN_BANG.format("") if bang_scan else r["chu"][:7000]))
        return chu, anh, bang_scan

    def liet_ke(self, loc=""):
        nen = self._ghi_chu_nen()
        c = self._mo()
        try:
            ds = chi_muc.chon_tai_lieu(c, loc) if loc.strip() else \
                c.execute("SELECT DISTINCT t.* FROM tai_lieu t JOIN tep p ON p.bam=t.bam AND p.con_ton_tai=1").fetchall()
            chua = [Path(x[0]).name for x in c.execute("SELECT p.duong_dan FROM tep p LEFT JOIN tai_lieu t ON t.bam=p.bam WHERE p.con_ton_tai=1 AND t.id IS NULL")]
        finally:
            c.close()
        ra = [f"{len(ds)} tài liệu PDF. Mặc định KHÔNG coi là còn hiệu lực: chỉ mục 'CÒN HIỆU LỰC' là đã được người dùng xác minh trong {self.ch['hieu_luc'].name}."]
        for k, nhan in chi_muc.NHAN.items():
            nhom = sorted((t for t in ds if t["trang_thai"] == k), key=lambda t: (t["loai"] or "", t["ma"]))
            if nhom:
                ra.append(f"\n## {nhan} ({len(nhom)})")
            for t in nhom:
                g = json.loads(t["ghi_chu"])
                ocr = f", OCR {t['trang_ocr']}" if t["trang_ocr"] else ""
                ra.append(f"- {t['ma']} | năm {t['nam'] or '?'} | {t['ten'][:120]} | {t['so_trang']} trang{ocr}, {g['dieu']} điều, {g['bang']} bảng | {t['ten_file']}"
                          + (f"\n  {t['can_cu']}" if t["can_cu"] else ""))
        if chua:
            ra.append(f"\nChưa có trong chỉ mục ({len(chua)}): " + "; ".join(chua))
        khac = [p.name for p in self.ch["thu_muc_pdf"].rglob("*") if p.suffix.lower() in (".doc", ".docx") and not p.name.startswith("~$") and not p.with_suffix(".pdf").exists()] if self.ch["thu_muc_pdf"].is_dir() else []
        if khac and not loc.strip():
            ra.append("Không phải PDF nên không được lập chỉ mục: " + "; ".join(khac))
        return "\n".join(ra) + nen

    def tien_do(self):
        if not self.ch["chi_muc"].exists():
            return {"trang_thai": "chua_co"}
        c = kho.mo(self.ch["chi_muc"], chi_doc=True)
        try:
            r = c.execute("SELECT gia_tri FROM thong_tin WHERE khoa='tien_do'").fetchone()
            d = json.loads(r[0]) if r else {"trang_thai": "chua_co"}
            d["dang_chay"] = self.dang_chay()
            if d["trang_thai"] == "dang_chay" and not d["dang_chay"]:
                d["trang_thai"] = "bi_ngat"
            d["tai_lieu"] = c.execute("SELECT count(*) FROM tai_lieu").fetchone()[0]
            d["doan"] = c.execute("SELECT count(*) FROM doan").fetchone()[0]
            d["embedding"] = c.execute("SELECT count(*) FROM vec").fetchone()[0]
            d.pop("t", None)
            return d
        finally:
            c.close()
