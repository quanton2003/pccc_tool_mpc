# -*- coding: utf-8 -*-
"""Phối hợp tra cứu tiêu chuẩn -> vẽ -> kiểm tra trong MỘT phiên MCP, bật server đúng theo cấu hình Claude Desktop.

    python tests/test_phoi_hop.py "<claude_desktop_config.json>"
Cần AutoCAD đang mở. Thông số lấy từ đoạn trích, không gõ sẵn trong kịch bản; không trích được thì dừng.
"""
import asyncio
import base64
import json
import re
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

loi = 0


def xet(ten, ok, tt=""):
    global loi
    loi += not ok
    print("[OK] " if ok else "[LỖI]", ten, str(tt)[:260])


async def main(cf):
    m = json.loads(Path(cf).read_text(encoding="utf-8"))["mcpServers"]["autocad-pccc"]
    async with Client(StdioServerParameters(command=m["command"], args=m["args"], cwd="C:\\")) as c:
        async def goi(ten, **kw):
            r = await c.call_tool(ten, kw)
            return r.is_error, "\n".join(x.text for x in r.content if x.type == "text"), [x for x in r.content if x.type == "image"]

        xet("Bật server bằng cấu hình Claude Desktop", len((await c.list_tools()).tools) == 18)
        e, s, _ = await goi("search_standards", cau_hoi="diện tích bảo vệ tối đa của một đầu phun và khoảng cách tối đa giữa các đầu phun theo nhóm nguy cơ", tai_lieu="TCVN 7336:2021")
        xet("Bước 1: tìm ra Bảng 1", not e and "Bảng 1" in s, s[:200])
        e, s, _ = await goi("get_clause", tai_lieu="TCVN 7336:2021", dieu="Bảng 1")
        trang = int(re.search(r"trang (\d+)", s)[1])
        hang = next((re.sub(r"\s+", " ", x).strip() for x in s.split("\n") if re.match(r"\s*(?:1|I)\s+0,08", x)), "")
        print("   Hàng nhóm 1:", hang)
        so = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:,\d+)?", hang)]
        e, t, anh = await goi("get_pdf_page", tai_lieu="TCVN 7336:2021", trang=trang)
        Path(sys.argv[2]).write_bytes(base64.b64decode(anh[0].data))
        xet("Bước 2: đọc bảng và ảnh trang gốc", bool(so) and len(anh) == 1, f"trang {trang}")
        kc = so[-1]
        xet("Khoảng cách tối đa trích được từ bảng", 2 <= kc <= 6, kc)
        e, s, _ = await goi("get_clause", tai_lieu="TCVN 7336:2021", dieu="5.2.12")
        cao = re.search(r"0,08 m đến 0,30 m", re.sub(r"\s+", " ", s))
        tr2 = re.search(r"trang (\d+)", s)[1]
        xet("Bước 3: cao độ đầu phun, Điều 5.2.12", cao is not None, tr2)
        e, s, _ = await goi("pccc_ve_phong_hoan_chinh", dai=24000, rong=15000, nhom_nguy_co="1", max_khoang_cach=int(kc * 1000), max_cach_tuong=int(kc * 500), ten_file="NGHIEM_THU_phoi_hop")
        r = json.loads(s)
        xet("Bước 4: vẽ theo thông số đã tra", not e and r["kiem_tra"]["ket_qua"] == "ĐẠT", r.get("kiem_tra"))
        ghi = [f"Khoảng cách đầu phun tối đa {kc:g} m: TCVN 7336:2021, Bảng 1, trang {trang} (chưa xác minh hiệu lực)",
               f"Đầu phun cách trần {cao[0]}: TCVN 7336:2021, Điều 5.2.12, trang {tr2} (chưa xác minh hiệu lực)"]
        e, s, _ = await goi("cad_ve", thao_tac=[{"loai": "text", "layer": "FP-TEXT", "noi_dung": g, "diem": [[0, -5000 - 500 * i]], "giua": False, "cao": 250} for i, g in enumerate(ghi)])
        xet("Bước 5: ghi trích dẫn lên bản vẽ", not e, s)
        e, s, _ = await goi("pccc_kiem_tra", nhom_nguy_co="1", max_khoang_cach=int(kc * 1000), vung=[0, 0, 24000, 15000])
        xet("Bước 6: kiểm tra bản vẽ theo cùng giới hạn", not e and "ĐẠT" in s and "KHÔNG ĐẠT" not in s, s)
        e, s, anh = await goi("cad_chup_anh", rong=1600)
        Path(sys.argv[3]).write_bytes(base64.b64decode(anh[0].data))
        e, s, _ = await goi("cad_luu_ban_ve", ten_file="NGHIEM_THU_phoi_hop_co_trich_dan")
        xet("Bước 7: lưu ra file mới", not e and Path(json.loads(s)["da_luu"]).is_file(), s)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(sys.argv[1]))
    print("KẾT QUẢ:", "ĐẠT" if not loi else f"{loi} LỖI")
    sys.exit(loi)
