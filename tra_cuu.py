# -*- coding: utf-8 -*-
"""Tra kho tiêu chuẩn từ dòng lệnh (cùng kết quả với công cụ MCP):

    python tra_cuu.py tim "khoảng cách đầu phun đến trần" [mã tài liệu]
    python tra_cuu.py dieu "TCVN 7336:2021" 5.2.12
    python tra_cuu.py trang "TCVN 7336:2021" 10 anh.png
    python tra_cuu.py ds [lọc]
    python tra_cuu.py tien_do
"""
import json
import sys
from pathlib import Path

from tieu_chuan import cong_cu


def main(a):
    k = cong_cu.KhoTieuChuan()
    if a[:1] == ["tim"] and len(a) > 1:
        print(k.tim(a[1], a[2] if len(a) > 2 else ""))
    elif a[:1] == ["dieu"] and len(a) == 3:
        print(k.dieu(a[1], a[2]))
    elif a[:1] == ["trang"] and len(a) in (3, 4):
        chu, anh, _ = k.trang(a[1], int(a[2]))
        print(chu)
        if len(a) == 4:
            with open(Path(a[3]), "xb") as f:           # không ghi đè file có sẵn
                f.write(anh)
    elif a[:1] == ["ds"]:
        print(k.liet_ke(a[1] if len(a) > 1 else ""))
    elif a[:1] == ["tien_do"]:
        print(json.dumps(k.tien_do(), ensure_ascii=False, indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main(sys.argv[1:]))
    except cong_cu.LoiTraCuu as e:
        print(e)
        sys.exit(1)
