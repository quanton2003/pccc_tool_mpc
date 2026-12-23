# -*- coding: utf-8 -*-
"""Lập chỉ mục (đoạn + FTS5 + embedding), xác định trạng thái hiệu lực, tìm kiếm lai."""
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import chia_doan as cd
from . import kho

# Trạng thái. Chỉ con người (hieu_luc.json) mới đặt được "con_hieu_luc".
NHAN = {
    "con_hieu_luc": "CÒN HIỆU LỰC (người dùng đã xác minh)",
    "chua_xac_minh": "CHƯA XÁC MINH HIỆU LỰC",
    "co_ban_moi_hon": "BẢN CŨ – trong kho có bản năm mới hơn cùng số hiệu",
    "bi_thay_the": "ĐÃ BỊ THAY THẾ",
    "het_hieu_luc": "HẾT HIỆU LỰC (người dùng đã xác minh)",
    "du_thao": "DỰ THẢO – không có giá trị áp dụng",
}
AN = ("co_ban_moi_hon", "bi_thay_the", "het_hieu_luc", "du_thao")


# ================================================================== embedding
class Nhung:
    """multilingual-e5-small int8, chạy CPU bằng onnxruntime. Thiếu mô hình thì hệ thống chỉ dùng FTS5."""

    def __init__(self, tm, luong=3):
        import numpy as np
        import onnxruntime as ort
        import tokenizers
        self.np = np
        o = ort.SessionOptions()
        o.intra_op_num_threads = luong
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.s = ort.InferenceSession(str(tm / "model.onnx"), o, providers=["CPUExecutionProvider"])
        self.tk = tokenizers.Tokenizer.from_file(str(tm / "tokenizer.json")).compile()
        self.vao = {i.name for i in self.s.get_inputs()}

    @staticmethod
    def co(tm):
        try:
            import numpy, onnxruntime, tokenizers  # noqa: F401,E401
        except ImportError:
            return False
        return (tm / "model.onnx").exists() and (tm / "tokenizer.json").exists()

    def __call__(self, ds):
        np = self.np
        ids = [self.tk.encode(x).ids for x in ds]
        ids = [i if len(i) <= 512 else i[:511] + [2] for i in ids]
        n = max(map(len, ids))
        a = np.array([i + [1] * (n - len(i)) for i in ids], dtype=np.int64)
        m = (a != 1).astype(np.int64)
        d = {"input_ids": a, "attention_mask": m}
        if "token_type_ids" in self.vao:
            d["token_type_ids"] = np.zeros_like(a)
        h = self.s.run(None, d)[0]
        v = (h * m[..., None]).sum(1) / m.sum(1, keepdims=True)
        return (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)


def _chu_nhung(ma, r):
    return "passage: " + re.sub(r"\s+", " ", f"{ma}. {r['duong_muc']}. {r['tieu_de'] if r['loai'] == 'bang' else ''} {r['chu']}")


def _bam_chu(s):
    return hashlib.sha1(s.encode()).hexdigest()


# ================================================================== lập chỉ mục
def _chat_luong(trang):
    """Tỉ lệ ký tự hợp lệ thô của trang OCR: từ có nguyên âm và không lẫn ký hiệu lạ."""
    tu = re.findall(r"\S+", trang)
    if len(tu) < 5:
        return None
    tot = sum(bool(re.fullmatch(r"[\W_]*(?:[^\W\d_]{1,8}|[\d.,/:×x%-]+|[A-ZĐ]{1,6}[\d.:-]*)[\W_]*", t)) for t in tu)
    return round(tot / len(tu), 3)


def _doc_json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}
    except (OSError, ValueError) as e:
        return {"_loi": f"{p.name} không đọc được: {e}"}


def _xoa_muc(c, tl):
    ids = [x[0] for x in c.execute("SELECT id FROM doan WHERE tai_lieu=?", (tl,))]
    c.executemany("DELETE FROM doan_fts WHERE rowid=?", [(i,) for i in ids])
    c.execute("DELETE FROM doan WHERE tai_lieu=?", (tl,))
    c.execute("DELETE FROM trang WHERE tai_lieu=?", (tl,))


def lap(c, ch, bao=None, lam_lai=False):
    """Chia đoạn cho tài liệu đã trích đủ trang mà chưa có chỉ mục (hoặc cách chia đã đổi)."""
    xong, thieu = [], []
    theo_file = _doc_json(ch["hieu_luc"]).get("theo_file", {})
    khoa_file = json.dumps(theo_file, sort_keys=True)
    cu = c.execute("SELECT gia_tri FROM thong_tin WHERE khoa='theo_file'").fetchone()
    lam_lai = lam_lai or bool(cu and cu[0] != khoa_file)
    da = set()
    for f in c.execute("SELECT * FROM tep WHERE con_ton_tai=1 ORDER BY duong_dan").fetchall():
        if f["bam"] in da:
            continue
        da.add(f["bam"])
        co = c.execute("SELECT id, pb, trang_ocr FROM tai_lieu WHERE bam=?", (f["bam"],)).fetchone()
        n_tho = c.execute("SELECT count(*), sum(kieu='thieu_ocr'), max(rowid_gia) FROM (SELECT kieu, trang rowid_gia FROM trang_tho WHERE bam=?)",
                          (f["bam"],)).fetchone()
        import pymupdf
        if co and co["pb"] == cd.PB_CHIA and not lam_lai:
            continue
        try:
            with pymupdf.open(f["duong_dan"]) as d:
                n = len(d)
        except Exception:
            continue
        if n_tho[0] < n:
            thieu.append(f"{Path(f['duong_dan']).name}: mới trích {n_tho[0]}/{n} trang")
            continue
        ten_file = Path(f["duong_dan"]).name
        tho = [json.loads(x[0]) for x in c.execute("SELECT du_lieu FROM trang_tho WHERE bam=? ORDER BY trang", (f["bam"],))]
        sach = cd.don_trang(tho)
        tt = cd.nhan_dien(ten_file, sach)
        tt.update({k: v for k, v in theo_file.get(ten_file, {}).items() if k in ("ma", "ten", "nam", "loai", "so")})
        doan = cd.chia(sach, tt)
        ghi = {"so": tt.get("so"), "sua_cho": tt.get("sua_cho"), "hop_nhat": tt.get("hop_nhat"), "ma_goc": tt.get("ma_goc"),
               "du_thao": tt["du_thao"], "hieu_luc_tu": cd.tim_hieu_luc(sach), "thay_the": cd.tim_thay_the(sach, tt.get("ma_goc") or tt["ma"]) if tt["ma"] else [],
               "gach_bo": sum(x["loai"] == "gach_bo" for x in doan), "bang": sum(x["loai"] == "bang" for x in doan),
               "dieu": len({(x["phan"], x["dieu"]) for x in doan if x["loai"] == "dieu"}), "cong_nghe": n_tho[1] or 0}
        chu = ["\n".join(cd._dong_chu(d) for d in t["dong"]) for t in sach]
        cl = [_chat_luong(s) if t["kieu"] == "ocr" else None for s, t in zip(chu, sach)]
        cl2 = [x for x in cl if x is not None]
        with c:
            if co:
                _xoa_muc(c, co["id"])
                c.execute("DELETE FROM tai_lieu WHERE id=?", (co["id"],))
            tl = c.execute("INSERT INTO tai_lieu(bam,ten_file,ma,loai,nam,ten,so_trang,trang_ocr,chat_luong,trang_thai,can_cu,ghi_chu,pb,lap_luc)"
                           " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (f["bam"], ten_file, tt["ma"] or ten_file, tt["loai"], tt["nam"], tt["ten"], n, sum(t["kieu"] == "ocr" for t in sach),
                            round(sum(cl2) / len(cl2), 3) if cl2 else None, "chua_xac_minh", "", json.dumps(ghi, ensure_ascii=False),
                            cd.PB_CHIA, kho.bay_gio())).lastrowid
            c.executemany("INSERT INTO trang VALUES(?,?,?,?,?,?)",
                          [(tl, i + 1, t["so_in"], t["kieu"], cl[i], re.sub("⟦(.*?)⟧", r"[đã gạch bỏ: \1]", chu[i])) for i, t in enumerate(sach)])
            for i, x in enumerate(doan):
                did = c.execute("INSERT INTO doan(tai_lieu,thu_tu,loai,phan,dieu,tieu_de,duong_muc,trang_dau,trang_cuoi,ocr,chu) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                (tl, i, x["loai"], x["phan"], x["dieu"], x["tieu_de"], x["duong_muc"], x["trang_dau"], x["trang_cuoi"], x["ocr"], x["chu"])).lastrowid
                phu = f"{x['duong_muc']} {x['tieu_de']}"
                c.execute("INSERT INTO doan_fts(rowid,ma,tieu_de,chu,khong_dau) VALUES(?,?,?,?,?)",
                          (did, tt["ma"] or "", phu, x["chu"], cd.chuan(phu + " " + x["chu"])))
        xong.append(tt["ma"] or ten_file)
        if bao:
            bao(len(xong), 0, f"Chia đoạn: {tt['ma'] or ten_file}")
    c.execute("INSERT OR REPLACE INTO thong_tin VALUES('theo_file',?)", (khoa_file,))
    c.commit()
    trang_thai(c, ch)
    return xong, thieu


def nhung_thieu(c, ch, bao=None, luong=4):
    """Tính embedding cho đoạn chưa có. Khóa theo nội dung nên chia lại đoạn không phải tính lại hết."""
    if not Nhung.co(ch["embedding"]):
        return 0
    c.execute("CREATE TABLE IF NOT EXISTS nhung(h TEXT PRIMARY KEY, v BLOB) WITHOUT ROWID")
    can = []
    for r in c.execute("SELECT d.*, t.ma FROM doan d JOIN tai_lieu t ON t.id=d.tai_lieu WHERE d.loai NOT IN ('muc_luc')"):
        s = _chu_nhung(r["ma"], r)
        can.append((r["id"], _bam_chu(s), s))
    co = {x[0] for x in c.execute("SELECT h FROM nhung")}
    viec = list({h: s for _, h, s in can if h not in co}.items())
    viec.sort(key=lambda x: len(x[1]))              # gom đoạn dài bằng nhau để đỡ đệm
    if viec:
        m, t0 = Nhung(ch["embedding"], luong), time.time()
        for i in range(0, len(viec), 8):
            lo = viec[i:i + 8]
            v = m([s for _, s in lo])
            c.executemany("INSERT OR REPLACE INTO nhung VALUES(?,?)", [(h, x.astype("float16").tobytes()) for (h, _), x in zip(lo, v)])
            c.commit()
            if bao:
                bao(min(i + 8, len(viec)), len(viec), f"Embedding {min(i + 8, len(viec))}/{len(viec)} ({time.time() - t0:.0f} s)")
    with c:
        c.execute("DELETE FROM vec")
        c.executemany("INSERT INTO vec SELECT ?, v FROM nhung WHERE h=?", [(i, h) for i, h, _ in can])
        c.execute("INSERT OR REPLACE INTO thong_tin VALUES('phien_ban_chi_muc',?)", (str(time.time()),))
    return len(viec)


# ================================================================== trạng thái hiệu lực
def _goc(ma):
    return (ma or "").split("/")[0].replace(" ", "").upper()


def trang_thai(c, ch):
    """Chỉ dựa vào (1) hieu_luc.json do người dùng xác minh, (2) câu 'thay thế' ghi trong tài liệu của kho, (3) năm ban hành."""
    hl = _doc_json(ch["hieu_luc"])
    xm = {_goc(x.get("ma")): x for x in hl.get("da_xac_minh", []) if x.get("ma") and x.get("trang_thai") in NHAN}
    ds = c.execute("SELECT DISTINCT t.* FROM tai_lieu t JOIN tep p ON p.bam=t.bam AND p.con_ton_tai=1").fetchall()
    g = {t["id"]: json.loads(t["ghi_chu"] or "{}") for t in ds}
    bi = defaultdict(list)
    for t in ds:
        if g[t["id"]].get("du_thao"):
            continue
        for thay, cu, tr, trich in g[t["id"]].get("thay_the", []):
            bi[_goc(cu)].append((thay, t["ma"], tr))
    # Hai file cùng mã nhưng nội dung khác nhau (bản thảo trước công bố, bản đánh máy lại...): phải báo, không coi là bản trùng
    khac_nd, cung_ma = defaultdict(list), defaultdict(list)
    for t in ds:
        cung_ma[t["ma"]].append(t)
    for nhom in cung_ma.values():
        if len(nhom) < 2:
            continue
        nd = {}
        for t in nhom:
            nd[t["id"]] = defaultdict(str)
            for x in c.execute("SELECT phan, dieu, chu FROM doan WHERE tai_lieu=? AND loai='dieu' ORDER BY thu_tu", (t["id"],)):
                nd[t["id"]][(x[0], x[1])] += cd.chuan(x[2])
        for a in nhom:
            for b in nhom:
                A, B = nd[a["id"]], nd[b["id"]]
                if a["id"] != b["id"] and sum(A[k] == B[k] for k in set(A) & set(B)) < 0.8 * max(len(A), len(B), 1):
                    khac_nd[a["id"]].append(b["ten_file"])
    moi_nhat = defaultdict(list)

    def ho(t):                                  # QCVN 01/BCT và QCVN 01/BXD là hai quy chuẩn khác nhau
        so, ma = g[t["id"]].get("so") or "", (g[t["id"]].get("ma_goc") or t["ma"]).split(" (")[0]
        return (t["loai"], so.split("-")[0], ma.split("/")[1] if "/" in ma else "") if t["loai"] == "QCVN" else (t["loai"], so, "")
    for t in ds:
        x = g[t["id"]]
        if x.get("so") and not x.get("sua_cho") and not x.get("du_thao") and t["loai"] in ("QCVN", "TCVN", "NFPA", "TCXDVN", "TCXD"):
            moi_nhat[ho(t)].append((t["nam"], t["ma"]))
    for t in ds:
        x, ma_goc = g[t["id"]], g[t["id"]].get("ma_goc") or t["ma"]
        chu = []
        if x.get("hieu_luc_tu"):
            chu.append(f"văn bản ban hành kèm trong file ghi hiệu lực từ {x['hieu_luc_tu']}")
        nam = [n for n in moi_nhat.get(ho(t), []) if n[0] > (t["nam"] or 0)]
        tt = "chua_xac_minh"
        u = xm.get(_goc(t["ma"])) or xm.get(_goc(ma_goc))
        if x.get("du_thao"):
            tt = "du_thao"
        elif u:
            tt = u["trang_thai"]
            chu.insert(0, f"{u.get('can_cu', '')} (xác minh: {u.get('nguoi', '?')}, {u.get('ngay', '?')})")
        elif bi.get(_goc(ma_goc)):
            tt = "bi_thay_the"
            chu.insert(0, "; ".join(sorted({f"{a} thay thế – ghi tại {b}, trang {p}" for a, b, p in bi[_goc(ma_goc)]})[:2]))
        elif nam and not x.get("sua_cho"):
            tt = "co_ban_moi_hon"
            chu.insert(0, f"kho có {max(nam)[1]} (suy theo năm, chưa thấy câu thay thế)")
        sua = [k["ma"] for k in ds if _goc(g[k["id"]].get("sua_cho")) == _goc(ma_goc) and k["id"] != t["id"] and not g[k["id"]].get("du_thao")]
        if sua:
            chu.append("CÓ SỬA ĐỔI, phải đọc kèm: " + ", ".join(sorted(set(sua))))
        hn = [k["ma"] for k in ds if g[k["id"]].get("hop_nhat") and _goc(g[k["id"]].get("ma_goc")) == _goc(t["ma"]) and k["id"] != t["id"]]
        if hn:
            chu.append("kho có bản hợp nhất, ưu tiên dùng: " + ", ".join(hn))
        if khac_nd.get(t["id"]):
            chu.insert(0, f"KHÁC NỘI DUNG với file cùng mã: {', '.join(khac_nd[t['id']])}; kỹ sư phải xác định bản chính thức, nêu rõ đang trích từ file {t['ten_file']}")
        if x.get("sua_cho"):
            chu.append(f"chỉ gồm phần sửa đổi của {x['sua_cho']}")
        if x.get("gach_bo"):
            chu.append(f"file có {x['gach_bo']} đoạn gạch ngang (nội dung cũ), đã tách khỏi kết quả tìm kiếm")
        c.execute("UPDATE tai_lieu SET trang_thai=?, can_cu=? WHERE id=?", (tt, "; ".join(s for s in chu if s), t["id"]))
    c.commit()
    return hl.get("_loi")


# ================================================================== tìm kiếm
_BO = set("va cua cac la co duoc cho theo voi trong khi thi mot nhung hay hoac tai ve de tu den o nao bao nhieu gi the phai can nhu bi do ra vao "
          "quy dinh yeu cau toi thieu the nao may".split())


class TimKiem:
    def __init__(self, ch):
        self.ch, self.pb, self.mo_hinh, self.V, self.ids = ch, None, None, None, None

    def giai_phong(self):
        self.pb = self.mo_hinh = self.V = self.ids = None

    def _nap_vec(self, c):
        pb = c.execute("SELECT gia_tri FROM thong_tin WHERE khoa='phien_ban_chi_muc'").fetchone()
        pb = pb[0] if pb else None
        if pb is None or not Nhung.co(self.ch["embedding"]):
            return False
        if self.mo_hinh is None:
            self.mo_hinh = Nhung(self.ch["embedding"])
        if pb != self.pb:
            np = self.mo_hinh.np
            r = c.execute("SELECT doan, v FROM vec").fetchall()
            if not r:
                return False
            self.ids = np.array([x[0] for x in r])
            self.V = np.frombuffer(b"".join(x[1] for x in r), dtype="float16").reshape(len(r), -1).astype("float32")
            self.pb = pb
        return True

    def tim(self, c, cau, tai_lieu=None, gom_cu=False, n=6):
        """-> (kết quả, thông tin). Mỗi kết quả là dict gồm hàng doan + tài liệu + khop (0-1)."""
        tl = {t["id"]: t for t in c.execute("SELECT DISTINCT t.* FROM tai_lieu t JOIN tep p ON p.bam=t.bam AND p.con_ton_tai=1")}
        if tai_lieu:
            chon = {t["id"] for t in chon_tai_lieu(c, tai_lieu)}
            if not chon:
                return [], {"loi": f"Kho không có tài liệu khớp '{tai_lieu}'. Dùng list_standards."}
            tl = {k: v for k, v in tl.items() if k in chon}
            gom_cu = True                               # người hỏi đã chỉ đích danh tài liệu
        co_dau = cd.bo_dau(cau) != cau
        tu_dau = re.findall(r"\w+", cau.lower())
        tu = [cd.bo_dau(t) for t in tu_dau]
        chinh = [i for i, t in enumerate(tu) if t not in _BO] or list(range(len(tu)))
        if not tu:
            return [], {"loi": "Câu tìm trống."}
        q = [f'khong_dau:"{tu[i]}"' for i in chinh]
        cap = [(i, i + 1) for i in range(len(tu) - 1) if i in chinh and i + 1 in chinh]
        q += [f'khong_dau:"{tu[i]} {tu[j]}"' for i, j in cap] * 2
        if co_dau:
            q += [f'{{ma tieu_de chu}}:"{tu_dau[i]}"' for i in chinh] + [f'{{tieu_de chu}}:"{tu_dau[i]} {tu_dau[j]}"' for i, j in cap] * 2
        diem, cos = defaultdict(float), {}
        for h, r in enumerate(c.execute("SELECT f.rowid, d.tai_lieu FROM doan_fts f JOIN doan d ON d.id=f.rowid WHERE doan_fts MATCH ? "
                                        "ORDER BY bm25(doan_fts, 4, 3, 1, 1) LIMIT 1500", (" OR ".join(q),))):
            if r[1] in tl and len(diem) < 90:
                diem[r[0]] += 1 / (15 + len(diem))
        co_vec = self._nap_vec(c)
        if co_vec:
            np = self.mo_hinh.np
            s = self.V @ self.mo_hinh(["query: " + cau])[0]
            hop = {x[0] for x in c.execute(f"SELECT id FROM doan WHERE tai_lieu IN ({','.join(map(str, tl))})")}
            h = 0
            for i in np.argsort(-s)[:4000]:
                k = int(self.ids[i])
                if k not in hop:
                    continue
                cos[k] = float(s[i])
                diem[k] += 1 / (15 + h)
                h += 1
                if h >= 90:
                    break
        if not diem:
            return [], {"co_embedding": co_vec, "an": Counter()}
        hang = {r["id"]: r for r in c.execute(f"SELECT * FROM doan WHERE id IN ({','.join(map(str, diem))})")}
        kq, an = [], Counter()
        nhom = [tu[i] for i in chinh]
        for k, d in diem.items():
            r = hang[k]
            t = tl[r["tai_lieu"]]
            if r["loai"] == "muc_luc" or (r["loai"] == "gach_bo" and not gom_cu):
                continue
            nd = " " + cd.chuan(f"{t['ma']} {t['ten']} {r['duong_muc']} {r['tieu_de']} {r['chu']}") + " "
            co = sum(f" {w} " in nd for w in nhom) / len(nhom)
            cum = sum(f" {tu[i]} {tu[j]} " in nd for i, j in cap) / len(cap) if cap else co
            khop = 0.5 * co + 0.5 * cum
            # Mức tin cậy tính theo chữ CÓ DẤU ("lương" khác "lượng"); trang OCR hay sai dấu nên chỉ trừ bớt
            tin = khop
            if co_dau:
                if r["ocr"]:
                    tin = 0.8 * khop
                else:
                    nd2 = " " + " ".join(re.findall(r"\w+", f"{t['ma']} {t['ten']} {r['duong_muc']} {r['tieu_de']} {r['chu']}".lower())) + " "
                    co2 = sum(f" {tu_dau[i]} " in nd2 for i in chinh) / len(chinh)
                    tin = 0.5 * co2 + 0.5 * (sum(f" {tu_dau[i]} {tu_dau[j]} " in nd2 for i, j in cap) / len(cap) if cap else co2)
            he_so = (0.55 + 0.45 * khop) * (0.75 if r["loai"] == "mo_dau" else 1) * (0.9 if len(r["chu"]) < 70 else 1)
            if "ưu tiên dùng" in (t["can_cu"] or ""):
                he_so *= 0.9
            kq.append({**dict(r), "tl": t, "khop": round(khop, 2), "tin": round(tin, 2), "cos": round(cos.get(k, 0), 3), "diem": d * he_so})
        kq.sort(key=lambda x: -x["diem"])
        ra, thay = [], {}
        for x in kq:
            t = x["tl"]
            if not gom_cu and t["trang_thai"] in AN:
                an[t["ma"]] += 1
                continue
            khoa = (_goc(json.loads(t["ghi_chu"]).get("ma_goc") or t["ma"]), x["phan"], x["dieu"], x["loai"], x["tieu_de"][:12] if x["loai"] == "bang" else x["chu"][:25] if "– phần" in x["chu"][:140] else "")
            if khoa in thay and thay[khoa]["tai_lieu"] != x["tai_lieu"] and "KHÁC NỘI DUNG" not in (t["can_cu"] or ""):
                thay[khoa].setdefault("trung", set()).add(t["ten_file"])
                continue
            thay[khoa] = x
            ra.append(x)
        return ra[:n], {"co_embedding": co_vec, "an": an}


def chon_tai_lieu(c, s):
    """Tìm tài liệu theo mã (thiếu năm cũng được), tên file hoặc từ trong tên."""
    ds = c.execute("SELECT DISTINCT t.* FROM tai_lieu t JOIN tep p ON p.bam=t.bam AND p.con_ton_tai=1").fetchall()
    g = lambda x: re.sub(r"[^A-Z0-9]", "", cd.bo_dau(x or "").upper())
    k = g(s)
    if not k:
        return []
    dung = [t for t in ds if k in (g(t["ma"]), g(t["ma"].split("/")[0]), g(t["ten_file"]), g(re.sub(r"\.pdf$", "", t["ten_file"], flags=re.I)))]
    # QCVN 07-2:2023 là một phần nằm trong file QCVN 07:2023
    m = cd.tim_ma(s.upper())
    if m and not dung:
        ma = m[0][0]
        co = {x[0] for x in c.execute("SELECT DISTINCT tai_lieu FROM doan WHERE phan LIKE ?", (ma.split("/")[0] + "%",))}
        dung = [t for t in ds if t["id"] in co]
    if not dung:
        n = re.match(r"^\s*(QCVN|TCVN|NFPA|TCXDVN|TCXD)?\s*(\d+(?:-\d+)?)\s*(?:[:/ ]\s*(\d{4}))?\s*(?:/\s*\w+)?\s*$", s, re.I)
        if n:
            dung = [t for t in ds if (json.loads(t["ghi_chu"]).get("so") or "").lstrip("0") == n[2].lstrip("0")
                    and (not n[1] or t["loai"] == n[1].upper()) and (not n[3] or str(t["nam"]) == n[3])]
        else:
            w = cd.chuan(s).split()
            dung = [t for t in ds if all(x in cd.chuan(f"{t['ma']} {t['ten']} {t['ten_file']}") for x in w)]
    else:                               # hỏi đúng mã thì kèm bản hợp nhất của chính mã đó
        ma = {_goc(t["ma"]) for t in dung}
        dung += [t for t in ds if t not in dung and _goc(json.loads(t["ghi_chu"]).get("ma_goc")) in ma]
    hang = lambda t: (t["trang_thai"] in AN, "ưu tiên dùng" in (t["can_cu"] or ""), "sua_cho" in (t["ghi_chu"] or "") and bool(json.loads(t["ghi_chu"]).get("sua_cho")),
                      -(t["nam"] or 0), -(1 - (t["trang_ocr"] or 0) / max(1, t["so_trang"])))
    return sorted(dung, key=hang)
