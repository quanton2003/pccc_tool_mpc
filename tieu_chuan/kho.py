# -*- coding: utf-8 -*-
"""Kho SQLite của tiêu chuẩn: lược đồ, quét thư mục, trích xuất từng trang (có thể ngắt và chạy tiếp)."""
import hashlib
import json
import os
import sqlite3
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
PB_CHU, PB_OCR = 3, 1       # tăng khi cách trích xuất đổi: buộc trích lại trang chữ / OCR lại trang scan

LUOC_DO = """
CREATE TABLE IF NOT EXISTS tep(                -- mỗi đường dẫn PDF tìm thấy
  duong_dan TEXT PRIMARY KEY, bam TEXT NOT NULL, kich_thuoc INTEGER, sua_luc INTEGER,
  con_ton_tai INTEGER DEFAULT 1, thay_luc TEXT);
CREATE TABLE IF NOT EXISTS trang_tho(          -- kết quả trích/OCR, khóa theo NỘI DUNG file
  bam TEXT, trang INTEGER, kieu TEXT, du_lieu TEXT, giay REAL, pb INTEGER, PRIMARY KEY(bam, trang)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tai_lieu(
  id INTEGER PRIMARY KEY, bam TEXT UNIQUE, ten_file TEXT, ma TEXT, loai TEXT, nam INTEGER, ten TEXT,
  so_trang INTEGER, trang_ocr INTEGER, chat_luong REAL, trang_thai TEXT, can_cu TEXT, ghi_chu TEXT,
  pb INTEGER, lap_luc TEXT);
CREATE TABLE IF NOT EXISTS trang(tai_lieu INTEGER, trang INTEGER, so_in TEXT, kieu TEXT, chat_luong REAL, chu TEXT,
  PRIMARY KEY(tai_lieu, trang)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS doan(
  id INTEGER PRIMARY KEY, tai_lieu INTEGER, thu_tu INTEGER, loai TEXT, phan TEXT, dieu TEXT, tieu_de TEXT, duong_muc TEXT,
  trang_dau INTEGER, trang_cuoi INTEGER, ocr INTEGER, chu TEXT);
CREATE INDEX IF NOT EXISTS doan_dieu ON doan(tai_lieu, dieu);
CREATE TABLE IF NOT EXISTS vec(doan INTEGER PRIMARY KEY, v BLOB);
CREATE TABLE IF NOT EXISTS thong_tin(khoa TEXT PRIMARY KEY, gia_tri TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS doan_fts USING fts5(ma, tieu_de, chu, khong_dau, tokenize="unicode61 remove_diacritics 0");
"""


def cau_hinh():
    f = GOC / "cau_hinh.json"
    c = json.loads(f.read_text(encoding="utf-8")).get("tieu_chuan", {}) if f.exists() else {}
    rieng = GOC / "du_lieu_tieu_chuan"
    return {
        "thu_muc_pdf": Path(c.get("thu_muc_pdf") or rieng / "pdf"),
        "chi_muc": Path(c.get("chi_muc") or rieng / "tieu_chuan.db"),
        "hieu_luc": Path(c.get("hieu_luc") or rieng / "hieu_luc.json"),
        "tessdata": GOC / "mo_hinh" / "tessdata",
        "embedding": GOC / "mo_hinh" / "e5",
        "tien_trinh": int(c.get("tien_trinh") or max(1, min(5, (os.cpu_count() or 2) // 2 - 1))),
    }


def mo(db, chi_doc=False):
    db = Path(db)
    if chi_doc:
        c = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=30, check_same_thread=False)
    else:
        db.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(db, timeout=60, check_same_thread=False)
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(LUOC_DO)
    c.row_factory = sqlite3.Row
    return c


def bay_gio():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def bam_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for k in iter(lambda: f.read(1 << 20), b""):
            h.update(k)
    return h.hexdigest()


def _cac_pdf(goc):
    goc = Path(goc)
    if not goc.is_dir():
        raise FileNotFoundError(f"Không thấy thư mục tiêu chuẩn: {goc}")
    return sorted(p for p in goc.rglob("*") if p.suffix.lower() == ".pdf" and p.is_file() and not p.name.startswith("~$"))


def quet(c, goc, ghi=True):
    """So thư mục với kho. File không đổi kích thước + giờ sửa thì không đọc lại nội dung."""
    cu = {r["duong_dan"]: dict(r) for r in c.execute("SELECT * FROM tep")}
    kq = {"moi": [], "doi": [], "mat": [], "giu": 0, "loi": []}
    thay = set()
    for p in _cac_pdf(goc):
        s = str(p)
        thay.add(s)
        try:
            st = p.stat()
            r = cu.get(s)
            if r and r["con_ton_tai"] and (r["kich_thuoc"], r["sua_luc"]) == (st.st_size, st.st_mtime_ns):
                kq["giu"] += 1
                continue
            bam = bam_file(p) if ghi or r else None
        except OSError as e:
            kq["loi"].append(f"{p.name}: {e}")
            continue
        if r and bam == r["bam"] and r["con_ton_tai"]:
            kq["giu"] += 1
        else:
            kq["doi" if r and r["con_ton_tai"] else "moi"].append(s)
        if ghi:
            c.execute("INSERT OR REPLACE INTO tep VALUES(?,?,?,?,1,?)", (s, bam, st.st_size, st.st_mtime_ns, bay_gio()))
    for s, r in cu.items():
        if r["con_ton_tai"] and s not in thay:
            kq["mat"].append(s)
            if ghi:
                c.execute("UPDATE tep SET con_ton_tai=0, thay_luc=? WHERE duong_dan=?", (bay_gio(), s))
    if ghi:
        c.commit()
    return kq


def trich_xuat(c, ch, bao=None, loc=None):
    """Trích mọi trang chưa có trong kho. Ghi từng trang nên ngắt lúc nào cũng chạy tiếp được."""
    import pymupdf
    from .trich_xuat import khoi_dong_tien_trinh, viec_trang
    tess = ch["tessdata"] if (ch["tessdata"] / "vie.traineddata").exists() else None
    viec, loi, da = [], [], set()
    for r in c.execute("SELECT duong_dan, bam, kich_thuoc FROM tep WHERE con_ton_tai=1 ORDER BY kich_thuoc").fetchall():
        if r["bam"] in da or (loc and loc.lower() not in r["duong_dan"].lower()):
            continue
        da.add(r["bam"])
        try:
            with pymupdf.open(r["duong_dan"]) as d:
                if d.needs_pass:
                    raise ValueError("PDF có mật khẩu")
                n = len(d)
        except Exception as e:
            loi.append(f"{Path(r['duong_dan']).name}: {e}")
            continue
        co = {x[0] for x in c.execute("SELECT trang FROM trang_tho WHERE bam=? AND pb >= CASE kieu WHEN 'ocr' THEN ? ELSE ? END"
                                      + ("" if tess is None else " AND kieu<>'thieu_ocr'"), (r["bam"], PB_OCR, PB_CHU))}
        viec += [(r["bam"], r["duong_dan"], i) for i in range(n) if i + 1 not in co]
    if not viec:
        return 0, loi
    t0, xong = time.time(), 0
    with ProcessPoolExecutor(min(ch["tien_trinh"], len(viec)), initializer=khoi_dong_tien_trinh) as ex:
        cho = {ex.submit(viec_trang, (p, i, str(tess) if tess else None)): (bam, p) for bam, p, i in viec}
        for f in as_completed(cho):
            bam, p = cho[f]
            so, kq, e = f.result()
            xong += 1
            if e:
                loi.append(f"{Path(p).name} trang {so + 1}: {e}")
            else:
                c.execute("INSERT OR REPLACE INTO trang_tho VALUES(?,?,?,?,?,?)",
                          (bam, so + 1, kq["kieu"], json.dumps(kq, ensure_ascii=False), None, max(PB_CHU, PB_OCR)))
                c.commit()
            if bao:
                bao(xong, len(viec), f"Trích trang {xong}/{len(viec)} ({time.time() - t0:.0f} s)")
    return xong, loi
