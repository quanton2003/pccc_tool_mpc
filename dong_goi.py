"""Đóng gói để chép sang máy khác:  python dong_goi.py [thư mục ra] [--khong-kho]
Tạo autocad_pccc_<ngày>.zip (trong outputs/ của dự án, không có thì Documents\\PCCC_AutoCAD_goi) gồm công cụ, kho tiêu chuẩn đã lập (chữ, OCR, embedding), sổ hiệu lực và mô hình.
Kèm cả tài liệu gốc (PDF, Word) để mọi máy giống nhau. Không kèm cấu hình máy này, bản sao lưu, .venv, bản vẽ. --khong-kho: chỉ công cụ (gói nhỏ)."""
import hashlib
import json
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from tieu_chuan import kho

GOC = Path(__file__).resolve().parent
BO = {".venv", "__pycache__", "backup_cau_hinh", "cau_hinh.json", "du_lieu_tieu_chuan", "danh_sach_file.json"}


def thu_muc_du_an():
    """Thư mục dự án chứa công cụ (có outputs, docs) trên máy gốc; None khi công cụ cài riêng, vd C:\\autocad_pccc."""
    d = GOC.parents[1] if len(GOC.parents) > 1 else None
    return d if d and (d / "outputs").is_dir() else None


def chep_kho(ch, dich):
    """Bản sao gọn, nhất quán của kho; không động tới kho đang dùng."""
    c = kho.mo(ch["chi_muc"], chi_doc=True)
    n, v = c.execute("SELECT count(*) FROM doan WHERE loai<>'muc_luc'").fetchone()[0], c.execute("SELECT count(*) FROM vec").fetchone()[0]
    td = (c.execute("SELECT gia_tri FROM thong_tin WHERE khoa='tien_do'").fetchone() or [""])[0]
    if not n or v < n or json.loads(td or "{}").get("trang_thai") != "xong":
        raise SystemExit(f"Kho chưa lập xong ({v}/{n} embedding): chạy lap_chi_muc.py trước khi đóng gói.")
    c.execute("VACUUM INTO ?", (str(dich),))
    c.close()
    k = sqlite3.connect(dich)
    assert k.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    k.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    co_kho = "--khong-kho" not in sys.argv
    ts = [a for a in sys.argv[1:] if not a.startswith("--")]
    da = thu_muc_du_an()
    ra = Path(ts[0]) if ts else da / "outputs" if da else Path.home() / "Documents" / "PCCC_AutoCAD_goi"
    ra.mkdir(parents=True, exist_ok=True)
    dich = ra / f"autocad_pccc_{datetime.now():%Y%m%d_%H%M%S}.zip"
    ch, goi = kho.cau_hinh(), Path("autocad_pccc")
    with tempfile.TemporaryDirectory() as tam:
        db = Path(tam) / "tieu_chuan.db"
        if co_kho:
            chep_kho(ch, db)
        with zipfile.ZipFile(dich, "x", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(GOC.rglob("*")):
                r = f.relative_to(GOC)
                if f.is_file() and not (BO | (set() if co_kho else {"mo_hinh"})) & set(r.parts):
                    z.write(f, goi / r)
            hd = da / "docs" / "HUONG_DAN_MCP_AUTOCAD.md" if da else None
            if hd and hd.exists():
                z.write(hd, goi / hd.name)
            if co_kho:
                z.write(db, goi / "du_lieu_tieu_chuan" / "tieu_chuan.db")
                if ch["hieu_luc"].exists():
                    z.write(ch["hieu_luc"], goi / "du_lieu_tieu_chuan" / "hieu_luc.json")
                for f in sorted(ch["thu_muc_pdf"].rglob("*")):
                    if f.is_file() and f.suffix.lower() in (".pdf", ".doc", ".docx") and not f.name.startswith("~$"):
                        z.write(f, goi / "du_lieu_tieu_chuan" / "pdf" / f.relative_to(ch["thu_muc_pdf"]))
        with zipfile.ZipFile(dich, "a", zipfile.ZIP_DEFLATED) as z:
            ds = {k.split("/", 1)[1]: hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist()}
            z.writestr("autocad_pccc/danh_sach_file.json", json.dumps({"goi": dich.stem, "file": ds}, ensure_ascii=False, indent=1))
            n = len(z.namelist())
    print(dich, f"({n} file, {dich.stat().st_size / 1e6:.0f} MB)")
