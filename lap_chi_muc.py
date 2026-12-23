# -*- coding: utf-8 -*-
"""Cập nhật kho tiêu chuẩn: quét PDF -> trích/OCR trang còn thiếu -> chia đoạn -> embedding.

    python lap_chi_muc.py                # cập nhật (chỉ xử lý phần mới/đổi; ngắt rồi chạy lại sẽ tiếp tục)
    python lap_chi_muc.py --chia-lai     # chia đoạn lại từ kết quả đã trích, không OCR lại
PDF gốc chỉ được mở đọc. Máy chủ MCP tự gọi file này ở nền khi phát hiện tài liệu mới.
"""
import json
import msvcrt
import sys
import time
import traceback

from tieu_chuan import chi_muc, kho


def ghi_tt(c, **k):
    c.execute("INSERT OR REPLACE INTO thong_tin VALUES('tien_do',?)", (json.dumps({**k, "luc": kho.bay_gio(), "t": time.time()}, ensure_ascii=False),))
    c.commit()


def main():
    ch = kho.cau_hinh()
    c = kho.mo(ch["chi_muc"])
    khoa = open(str(ch["chi_muc"]) + ".khoa", "a+")
    khoa.seek(0)
    try:                                        # hệ điều hành tự nhả khóa nếu tiến trình chết
        msvcrt.locking(khoa.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print("Đang có một tiến trình lập chỉ mục khác chạy.")
        return 2
    cuoi = [0.0]

    def bao(i, n, s):
        if time.time() - cuoi[0] > 2 or i == n:
            cuoi[0] = time.time()
            ghi_tt(c, trang_thai="dang_chay", buoc=s, xong=i, tong=n)
            print(s, flush=True)

    t0 = time.time()
    try:
        ghi_tt(c, trang_thai="dang_chay", buoc="Quét thư mục", xong=0, tong=0)
        q = kho.quet(c, ch["thu_muc_pdf"])
        chia, _ = chi_muc.lap(c, ch, bao, "--chia-lai" in sys.argv)      # tài liệu đã trích đủ: tra được ngay
        so, loi = kho.trich_xuat(c, ch, bao)
        them, thieu = chi_muc.lap(c, ch, bao)
        nh = chi_muc.nhung_thieu(c, ch, bao)
        kq = {"moi": len(q["moi"]), "doi": len(q["doi"]), "mat": len(q["mat"]), "trang_da_trich": so, "tai_lieu_da_lap": sorted(set(chia + them)),
              "embedding_moi": nh, "loi": (q["loi"] + loi + thieu)[:20], "giay": round(time.time() - t0)}
        ghi_tt(c, trang_thai="xong", ket_qua=kq)
        print(json.dumps(kq, ensure_ascii=False))
        return 1 if kq["loi"] else 0
    except Exception as e:
        traceback.print_exc()
        ghi_tt(c, trang_thai="loi", buoc=f"{type(e).__name__}: {e}")
        return 1


if __name__ == "__main__":
    for f in (sys.stdout, sys.stderr):
        if f:
            f.reconfigure(encoding="utf-8")
    sys.exit(main())
