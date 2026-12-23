"""Kiểm thử đầu-cuối: MCP client chính thức -> stdio -> server.py -> AutoCAD đang mở.

    python tests/test_autocad.py                     # chỉ giao thức và rào an toàn đầu vào (không cần AutoCAD)
    python tests/test_autocad.py --cad [goc.dwg]     # thêm vẽ mẫu; goc.dwg dùng để thử "không đụng file gốc"
    python tests/test_autocad.py --mau               # chạy 5 bản mẫu có sẵn
Bản vẽ và ảnh thử nằm trong thư mục xuất (thu_muc_xuat).
"""
import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

from mcp import Client, StdioServerParameters

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))
import cad_an_toan as at  # noqa: E402

loi = 0


def xet(ten, ok, tt=""):
    global loi
    loi += not ok
    print("[OK] " if ok else "[LỖI]", ten, tt)


async def main():
    tham_so = StdioServerParameters(command=sys.executable, args=[str(GOC / "server.py")])
    async with Client(tham_so) as c:
        async def goi(ten, **kw):
            t = time.time()
            r = await c.call_tool(ten, kw)
            s = r.content[0]
            s = s.text if s.type == "text" else s
            print(f"  -> {ten} {time.time() - t:.1f}s", "LỖI " + s[:300] if r.is_error else "")
            return r.is_error, s

        async def lay(ten, **kw):
            e, s = await goi(ten, **kw)
            if e:
                raise SystemExit(f"{ten}: {s}")
            return json.loads(s) if isinstance(s, str) else s

        ds = (await c.list_tools()).tools
        n = len(json.dumps([t.model_dump(mode="json", exclude_none=True) for t in ds], ensure_ascii=False))
        xet("Kết nối stdio, liệt kê công cụ", len(ds) == 18, f"{len(ds)} công cụ, {n} ký tự mô tả")
        e, s = await goi("pccc_tra_cuu", tu_khoa="cỡ ống")
        xet("Tra cứu kiến thức", not e and "thủy lực" in s)
        e, _ = await goi("cad_doc_ban_ve", duong_dan=r"\\may_la\chia_se\a.dwg")
        xet("Từ chối đường dẫn mạng lạ", e)
        e, _ = await goi("cad_ve", thao_tac=[{"loai": "lenh", "ten": "x"}])
        xet("Từ chối thao tác lạ", e)
        e, s = await goi("pccc_bo_tri_sprinkler", phong=[{"vung": [0, 0, 9000, 9000]}], chi_tinh=True)
        xet("Bắt buộc khai nhóm nguy cơ cháy", e and "nhom_nguy_co" in s)
        e, s = await goi("pccc_bo_tri_sprinkler", nhom_nguy_co="5", max_khoang_cach=4000, phong=[{"vung": [0, 0, 9000, 9000]}], chi_tinh=True)
        xet("Từ chối khoảng cách vượt Bảng 1", e and "Bảng 1" in s)
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="4.1", phong=[{"vung": [0, 0, 30000, 30000]}], chi_tinh=True)
        xet("Cảnh báo cỡ trục theo vận tốc", "m/s" in str(r["phong"][0].get("canh_bao")), r["phong"][0].get("canh_bao"))

        if "--mau" in sys.argv:
            for m in ("phong_10x8_6_dau", "phong_10x8_buoc_3m", "nha_1000m2_mach_vong", "phong_15x20_kien_truc",
                      "phong_15x20_sprinkler_hong_nuoc"):
                r = await lay("pccc_ve_ban_mau", mau=m)
                xet(f"Bản mẫu {m}", (r["ket_qua"] == "ĐẠT" or m == "phong_10x8_6_dau") and not r["loi"] and Path(r["file"]).is_relative_to(at.XUAT), r)
        if "--cad" not in sys.argv:
            return

        tt = await lay("cad_trang_thai")
        cua_nguoi_dung = {b["ten"]: b["doi_tuong"] for b in tt["ban_ve"] if not b["duoc_sua"]}
        print("  ", tt)
        for ten in list(cua_nguoi_dung)[:1]:
            e, _ = await goi("cad_ve", ban_ve=ten, thao_tac=[{"loai": "line", "diem": [[0, 0], [1, 1]]}])
            xet("Từ chối vẽ vào bản vẽ của người dùng", e)
            e, _ = await goi("cad_luu_ban_ve", ban_ve=ten)
            xet("Từ chối lưu bản vẽ của người dùng", e)

        # 1. bản vẽ hoàn chỉnh trong một lần gọi
        r = await lay("pccc_ve_phong_hoan_chinh", dai=24000, rong=15000, nhom_nguy_co="2", ten_file="MAU_MCP_Phong_24x15")
        print("  ", r)
        xet("Phòng 24x15: tự kiểm tra", r["kiem_tra"]["ket_qua"] == "ĐẠT", r["kiem_tra"])
        xet("Phòng 24x15: 40 đầu phun, file có thật", r["vat_tu"].get("Đầu phun sprinkler") == 40
            and Path(r["da_luu"]).is_file() and Path(r["csv"]).is_file())
        tk = await lay("pccc_thong_ke_vat_tu")
        xet("Thống kê lại khớp (bỏ chú thích)", {b["ten"]: b["so_luong"] for b in tk["thiet_bi"]}
            == {k: v for k, v in r["vat_tu"].items() if not k.startswith("Ống")}, tk)
        for ten, vung in (("toan_bo", None), ("phong_to", [-5000, -500, 9000, 9000])):
            e, a = await goi("cad_chup_anh", vung=vung, rong=1600)
            import base64
            p = at.ten_moi(f"MAU_MCP_{ten}", ".png")
            p.write_bytes(base64.b64decode(a.data))
            xet(f"Chụp ảnh {ten}", not e and p.stat().st_size > 5000, p)

        # 2. thao tác rời theo lô, hủy khi lỗi
        b = (await lay("cad_chuan_bi_ban_ve"))["ban_lam_viec"]
        r = await lay("cad_ve", thao_tac=[
            {"loai": "layer", "ten": "TEST-LAYER", "mau": 3, "net_in": 30, "kieu_net": "DASHED2"},
            {"loai": "line", "layer": "TEST-LAYER", "diem": [[0, 0], [5000, 0]]},
            {"loai": "rect", "layer": "PHONG", "diem": [[0, 1000], [12000, 9000]]},
            {"loai": "rect", "layer": "PHONG", "diem": [[13000, 1000], [15500, 9000]]},
            {"loai": "polyline", "layer": "PHONG", "kin": True, "diem": [[0, 10000], [9000, 10000], [0, 15000]]},
            {"loai": "text", "noi_dung": "Phòng thử nghiệm", "diem": [[6000, 500]]},
            {"loai": "block", "ten": "BC_SMOKE", "diem": [[3000, 5400], [9000, 5400]]},
            {"loai": "block", "ten": "BC_PANEL", "diem": [[12000, 500]]},
            {"loai": "dim", "diem": [[0, 1000], [12000, 1000], [6000, -800]]}])
        xet("Vẽ theo lô", r["da_ve"] == 9, r)
        truoc = (await lay("cad_doc_ban_ve"))["so_doi_tuong"]
        e, _ = await goi("cad_ve", thao_tac=[{"loai": "line", "diem": [[0, 0], [9, 9]]},
                                             {"loai": "block", "ten": "KHONG_CO", "diem": [[0, 0]]}])
        d = await lay("cad_doc_ban_ve")
        xet("Lỗi giữa chừng thì hủy cả lô", e and d["so_doi_tuong"] == truoc, d)
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="2", layer_phong="PHONG", nguon="cuoi")
        xet("Bố trí theo layer phòng, bỏ hình tam giác", len(r["phong"]) == 2 and r["kiem_tra"] == "ĐẠT"
            and len(r["bo_qua_khong_chu_nhat"]) == 1, r)
        r = await lay("pccc_ve_duong_ong", ong_dung_m={"DN65": 3.5}, tuyen=[
            {"dn": "DN65", "diem": [[20000, 0], [20000, 8000], [26000, 8000]]}, {"dn": "DN40", "diem": [[20000, 4000], [25000, 4000]]}])
        xet("Vẽ đường ống", r["chieu_dai_m"] == {"DN65": 14, "DN40": 5}
            and r["phu_kien_uoc_tinh"] == {"Tê": 1, "Co": 1, "Tứ thông": 0}, r)
        tk = await lay("pccc_thong_ke_vat_tu", ve_bang_tai=[30000, 9000], xuat_csv=True)
        xet("Thống kê có đoạn đứng", {o["co"]: o["tong_m"] for o in tk["ong"]}.get("DN65") == 17.5, tk["ong"])
        p1 = (await lay("cad_luu_ban_ve", ten_file="THU_thao_tac_roi"))["da_luu"]
        p2 = (await lay("cad_luu_ban_ve"))["da_luu"]
        xet("Lưu hai lần ra hai file", p1 != p2 and Path(p1).is_file() and Path(p2).is_file(), [p1, p2])

        # 2b. chỉ vẽ đầu phun, ống hệ khác, hơn 100 phòng
        b = (await lay("cad_chuan_bi_ban_ve"))["ban_lam_viec"]
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="5", phong=[{"vung": [0, 0, 12000, 9000]}], ve_ong=False)
        xet("Chỉ vẽ đầu phun: không báo thiếu ống", r["kiem_tra"] == "ĐẠT", r["kiem_tra"])
        r = await lay("pccc_kiem_tra", vung=[0, 0, 12000, 9000])
        xet("Kiểm tra thiếu nhóm nguy cơ thì không cho ĐẠT", "KHÔNG ĐẠT" in r["ket_qua"] and "nhóm nguy cơ" in str(r["muc"]))
        await lay("cad_ve", thao_tac=[{"loai": "block", "ten": "PC_SPRINKLER", "diem": [[30000, 0], [31000, 0]]},
                                      {"loai": "line", "layer": "ONG GIO", "diem": [[0, -9000], [5000, -9000]]},
                                      {"loai": "line", "layer": "FP-DN50", "diem": [[0, -8000], [5000, -8000]]}])
        r = await lay("pccc_kiem_tra", nhom_nguy_co="2", vung=[29000, -1000, 32000, 1000])
        xet("Đầu phun cách nhau 1 m bị báo", any("tối thiểu" in m["muc"] and not m["dat"] for m in r["muc"]))
        tk = await lay("pccc_thong_ke_vat_tu")
        xet("Không tính ống gió, có nêu tên", [o["co"] for o in tk["ong"]] == ["DN50"] and tk.get("layer_ong_bo_qua") == ["ONG GIO"], tk)
        tk = await lay("pccc_thong_ke_vat_tu", layer_ong={"ONG GIO": "DN80"})
        xet("Gán tay bằng layer_ong thì được tính", [o["co"] for o in tk["ong"]] == ["DN50", "DN80"] and "layer_ong_bo_qua" not in tk)
        await lay("cad_ve", thao_tac=[{"loai": "rect", "layer": "PHONG-NHIEU", "diem": [[i % 15 * 4000, 20000 + i // 15 * 4000],
                                      [i % 15 * 4000 + 3000, 23000 + i // 15 * 4000]]} for i in range(105)])
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="2", layer_phong="PHONG-NHIEU", chi_tinh=True)
        xet("Đọc đủ 105 phòng trên layer", r["so_phong"] == 105 and r["tong_dau_phun"] == 105, r["so_phong"])

        # 2c. phòng trùng, khung bao; thống kê theo vùng; trục phòng một hàng
        await lay("cad_chuan_bi_ban_ve")
        hcn = lambda x0, y0, x1, y1: {"loai": "rect", "layer": "PHONG", "diem": [[x0, y0], [x1, y1]]}
        await lay("cad_ve", thao_tac=[hcn(0, 0, 8000, 8000), hcn(0, 0, 8000, 8000), hcn(9000, 0, 17000, 8000), hcn(-500, -500, 17500, 8500)])
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="2", layer_phong="PHONG", chi_tinh=True)
        xet("Bỏ phòng trùng và khung bao, có nêu ra", r["so_phong"] == 2 and len(r["bo_qua_khong_phai_phong"]) == 2, r)
        r = await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="2", phong=[{"vung": [i * 10000, 0, i * 10000 + 8000, 8000]} for i in range(12)])
        xet("Tự kiểm tra đủ 12 phòng", r["so_phong_da_kiem"] == 12 and r["kiem_tra"] == "ĐẠT", r["kiem_tra"])
        ca = {o["co"]: o["tong_m"] for o in (await lay("pccc_thong_ke_vat_tu"))["ong"]}
        tk = await lay("pccc_thong_ke_vat_tu", vung=[8000, 8000, 0, 0])     # hai góc ngược thứ tự
        mot = {o["co"]: o["tong_m"] for o in tk["ong"]}
        xet("Thống kê theo vùng chia ống cắt qua biên", abs(mot["DN100"] - (ca["DN100"] / 12 - 1)) < .02 and "chỉ tính phần nằm trong vùng" in str(tk["luu_y"]), [ca, mot])
        await lay("cad_chuan_bi_ban_ve")
        await lay("pccc_bo_tri_sprinkler", nhom_nguy_co="2", phong=[{"vung": [0, 0, 20000, 3000]}], dn_truc="DN80")
        tk = await lay("pccc_thong_ke_vat_tu")
        xet("Phòng một hàng dùng đúng cỡ trục yêu cầu", [o["co"] for o in tk["ong"]] == ["DN80"], tk["ong"])

        # 2d. hơn 1500 đoạn ống, hơn 1200 chữ
        await lay("cad_chuan_bi_ban_ve")
        await lay("cad_ve", thao_tac=[{"loai": "line", "layer": "FP-DN25", "diem": [[i * 3000, 0], [i * 3000 + 3000, 0]]} for i in range(1600)]
                  + [{"loai": "line", "layer": "FP-DN25", "diem": [[3000, 0], [3000, 3000]]},
                     {"loai": "block", "ten": "PC_SPRINKLER", "diem": [[3000, 0], [6000, 0], [9000, 0]]}])
        await lay("cad_ve", thao_tac=[{"loai": "text", "noi_dung": f"T{i}", "diem": [[i * 1500, 9000]]} for i in range(1300)]
                  + [{"loai": "text", "noi_dung": "DE", "diem": [[1299 * 1500, 9000]]}])
        r = await lay("pccc_kiem_tra", nhom_nguy_co="2")
        m = {x["muc"]: x["dat"] for x in r["muc"]}
        xet("Hơn 1500 đoạn ống vẫn xét được", m.get("Mọi đầu phun nằm trên ống") and m.get("Ống liền một mạng"), m)
        xet("Chữ đè thứ 1301 vẫn bị phát hiện", m["Chữ không chồng lấn"] is False)
        tk = await lay("pccc_thong_ke_vat_tu")
        xet("Hơn 1500 đoạn ống vẫn đếm phụ kiện", tk["phu_kien_uoc_tinh"] == {"Tê": 1}, tk["phu_kien_uoc_tinh"])

        # 2e. bản sao giữ xref tương đối, báo xref thiếu
        import acad_com
        import tempfile
        tm = Path(tempfile.mkdtemp(prefix="xref thử "))

        def tao():
            app = at.ung_dung()
            for ten in ("nen", "mat"):
                d = acad_com.new_metric_doc(app)
                d.ModelSpace.AddLine(acad_com.pt(0, 0), acad_com.pt(9000, 5000))
                acad_com.save_as(app, d, tm / f"{ten}.dwg")
                d.Close(False)
                at.cho_ban_hien_hanh(app)
            d = acad_com.new_metric_doc(app)
            acad_com.save_as(app, d, tm / "tam.dwg")
            for ten in ("nen", "mat"):
                d.ModelSpace.AttachExternalReference(str(tm / f"{ten}.dwg"), ten, acad_com.pt(0, 0), 1, 1, 1, 0, False)
                d.Blocks.Item(ten).Path = f".\\{ten}.dwg"
            acad_com.save_as(app, d, tm / "THU_xref.dwg")
            d.Close(False)
            at.cho_ban_hien_hanh(app)
        await at.chay(tao)
        (tm / "mat.dwg").unlink()
        bam = hashlib.sha256((tm / "THU_xref.dwg").read_bytes()).hexdigest()
        r = await lay("cad_chuan_bi_ban_ve", duong_dan_goc=str(tm / "THU_xref.dwg"))
        d = await lay("cad_doc_ban_ve")
        xet("Bản sao nối lại xref tương đối", r.get("xref_da_noi_lai") == ["nen"] and d["pham_vi"][2] >= 9000, [r, d["pham_vi"]])
        xet("Báo xref không tìm thấy", len(r.get("xref_khong_tim_thay", [])) == 1 and "THIẾU" in r["luu_y"])
        xet("File gốc có xref giữ nguyên", hashlib.sha256((tm / "THU_xref.dwg").read_bytes()).hexdigest() == bam)

        # 3. file gốc không đổi
        goc = next((a for a in sys.argv[1:] if a.lower().endswith(".dwg")), None)
        if goc:
            bam = lambda: (hashlib.sha256(Path(goc).read_bytes()).hexdigest(), Path(goc).stat().st_mtime_ns)
            h = bam()
            r = await lay("cad_doc_ban_ve", duong_dan=goc)
            print("  ", r)
            r = await lay("cad_chuan_bi_ban_ve", duong_dan_goc=goc)
            await lay("cad_ve", thao_tac=[{"loai": "text", "noi_dung": "GHI CHÚ TRÊN BẢN SAO", "diem": [[0, 30000]]}])
            s = await lay("cad_luu_ban_ve")
            xet("File gốc giữ nguyên từng byte", bam() == h, s)

        sau = {x["ten"]: x["doi_tuong"] for x in (await lay("cad_trang_thai"))["ban_ve"]}
        xet("Bản vẽ người dùng không đổi, vẫn mở", all(sau.get(k) == v for k, v in cua_nguoi_dung.items()), cua_nguoi_dung)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
    print("KẾT QUẢ:", "ĐẠT" if not loi else f"{loi} LỖI")
    sys.exit(loi)
