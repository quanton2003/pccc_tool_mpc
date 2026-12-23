# -*- coding: utf-8 -*-
"""Đối chiếu thư mục đã giải nén với danh_sach_file.json của gói: thiếu file hoặc file khác nội dung thì báo lỗi."""
import hashlib
import json
import sys
from pathlib import Path

GOC = Path(__file__).resolve().parent
DOI_DUOC = {"tieu_chuan.db", "hieu_luc.json"}       # thay đổi khi sử dụng: chỉ kiểm có mặt

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ds = GOC / "danh_sach_file.json"
    if not ds.exists():
        print("Không có danh_sach_file.json (không phải bản giải nén từ gói): bỏ qua.")
        sys.exit(0)
    d = json.loads(ds.read_text(encoding="utf-8"))
    thieu = [k for k in d["file"] if not (GOC / k).is_file()]
    khac = [k for k, h in d["file"].items() if k not in thieu and Path(k).name not in DOI_DUOC
            and hashlib.sha256((GOC / k).read_bytes()).hexdigest() != h]
    for k in thieu:
        print("THIẾU:", k)
    for k in khac:
        print("KHÁC NỘI DUNG:", k)
    print(f"Gói {d['goi']}: {len(d['file'])} file, thiếu {len(thieu)}, khác {len(khac)}")
    sys.exit(1 if thieu or khac else 0)
