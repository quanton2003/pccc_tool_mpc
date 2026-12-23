# -*- coding: utf-8 -*-
"""Kiểm thử kho tiêu chuẩn.

    python tests/test_tieu_chuan.py          # PDF giả tạo trong thư mục tạm: trích, OCR, gạch bỏ, mới/đổi/mất, hiệu lực
    python tests/test_tieu_chuan.py --kho    # thêm: câu hỏi có đáp án biết trước trên kho thật, gọi qua MCP stdio
"""
import asyncio
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))
import pymupdf  # noqa: E402
from tieu_chuan import chi_muc, chia_doan as cd, cong_cu, kho  # noqa: E402

HONG = []
PHONG = r"C:\Windows\Fonts\arial.ttf"


def xet(ten, dung, them=""):
    print(("[OK]  " if dung else "[LỖI] ") + ten + (f"  ({them})" if them else ""), flush=True)
    if not dung:
        HONG.append(ten)


def tao_pdf(p, trang, scan=False, gach=None):
    d = pymupdf.open()
    for noi_dung in trang:
        t = d.new_page()
        for i, s in enumerate(noi_dung):
            t.insert_text((60, 70 + 20 * i), s, fontname="ar", fontfile=PHONG, fontsize=12)
            if gach and gach in s:
                r = t.search_for(s)[0]
                t.draw_line((r.x0, (r.y0 + r.y1) / 2 + 1), (r.x1, (r.y0 + r.y1) / 2 + 1), width=0.7)
    if scan:
        d2 = pymupdf.open()
        for t in d:
            px = t.get_pixmap(dpi=200)
            d2.new_page(width=t.rect.width, height=t.rect.height).insert_image(t.rect, pixmap=px)
        d = d2
    d.save(p)


def bam_het(tm):
    return {str(p): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in Path(tm).rglob("*.pdf")}


CU = [["TCVN 9001:2010", "TIÊU CHUẨN QUỐC GIA", "HỆ THỐNG THỬ NGHIỆM GIẢ ĐỊNH A"],
      ["TCVN 9001:2010", "1 Phạm vi áp dụng", "1.1 Tiêu chuẩn này dùng để thử phần mềm.", "2 Yêu cầu", "2.1 Khoảng cách van không quá 7 m."]]
MOI = [["TCVN 9001:2020", "TIÊU CHUẨN QUỐC GIA", "HỆ THỐNG THỬ NGHIỆM GIẢ ĐỊNH B", "TCVN 9001:2020 thay thế TCVN 9001:2010."],
       ["TCVN 9001:2020", "1 Phạm vi áp dụng", "1.1 Tiêu chuẩn này dùng để thử phần mềm.", "2 Yêu cầu", "2.1 Khoảng cách van không quá 9 m.",
        "2.2 Quy định cũ đã bỏ về màu sơn đỏ.", "2.3 Áp suất thử không nhỏ hơn 1,2 MPa."]]


def thu_gia():
    tam = Path(tempfile.mkdtemp(prefix="kho thử "))             # có dấu cách và dấu tiếng Việt
    pdf = tam / "pdf" / "thư mục con"
    pdf.mkdir(parents=True)
    ch = {**kho.cau_hinh(), "thu_muc_pdf": tam / "pdf", "chi_muc": tam / "cm" / "t.db", "hieu_luc": tam / "hl.json", "tien_trinh": 2}
    tao_pdf(pdf / "cũ.pdf", CU)
    tao_pdf(tam / "pdf" / "mới (scan).pdf", MOI, scan=True)
    tao_pdf(tam / "pdf" / "gạch.pdf", [[s.replace("9001:2020", "9002:2021") for s in t] for t in MOI], gach="2.2 ")
    truoc = bam_het(tam)
    c = kho.mo(ch["chi_muc"])

    def cap_nhat():
        q = kho.quet(c, ch["thu_muc_pdf"])
        n, loi = kho.trich_xuat(c, ch)
        xong, _ = chi_muc.lap(c, ch)
        return q, n, xong, loi

    q, n, xong, loi = cap_nhat()
    xet("Quét cả thư mục con, trích 6 trang, 3 tài liệu", len(q["moi"]) == 3 and n == 6 and len(xong) == 3 and not loi, f"{q} {loi}")
    q, n, xong, _ = cap_nhat()
    xet("Chạy lại: không xử lý lại gì", q["giu"] == 3 and n == 0 and not xong)
    ds = {t["ma"]: t for t in c.execute("SELECT * FROM tai_lieu")}
    xet("Nhận mã tài liệu, kể cả bản scan", {"TCVN 9001:2010", "TCVN 9001:2020", "TCVN 9002:2021"} == set(ds), str(list(ds)))
    xet("OCR tiếng Việt đọc đúng số liệu", bool(c.execute("SELECT 1 FROM doan WHERE ocr=1 AND dieu='2.1' AND chu LIKE '%Khoảng cách van không quá 9 m%'").fetchone()))
    xet("Tài liệu bị thay thế nhận theo câu ghi trong văn bản", ds["TCVN 9001:2010"]["trang_thai"] == "bi_thay_the" and "trang 1" in ds["TCVN 9001:2010"]["can_cu"],
        ds["TCVN 9001:2010"]["can_cu"])
    xet("Tài liệu mới vẫn là chưa xác minh", ds["TCVN 9001:2020"]["trang_thai"] == "chua_xac_minh")
    k = cong_cu.KhoTieuChuan()
    k.ch, k.tk.ch = ch, ch
    k.quet_luc = time.time() + 9999                             # không tự chạy nền trong lúc thử
    r = k.tim("khoảng cách van không quá bao nhiêu")
    xet("Tìm kiếm ẩn tài liệu cũ và báo đã ẩn", "9 m" in r and "7 m" not in r and "Đã ẩn" in r)
    xet("gom_tai_lieu_cu hiện bản cũ kèm nhãn", "ĐÃ BỊ THAY THẾ" in k.tim("khoảng cách van không quá bao nhiêu", gom_cu=True))
    r = k.dieu("TCVN 9002", "2")
    xet("Nội dung gạch ngang không lẫn vào điều", "màu sơn" not in r and "1,2 MPa" in r and "gạch ngang" in r, r[-500:] if "màu sơn" in r else "")
    try:
        k.dieu("TCVN 9001:2020", "8.8")
        xet("Điều không tồn tại phải báo lỗi", False)
    except cong_cu.LoiTraCuu as e:
        xet("Điều không tồn tại phải báo lỗi", "Không suy đoán" in str(e))
    xet("Câu hỏi ngoài kho bị cảnh báo", re.search("KHỚP YẾU|KHÔNG TÌM THẤY", k.tim("định mức tiêu hao xi măng cho cột bê tông")) is not None)
    ch["hieu_luc"].write_text(json.dumps({"da_xac_minh": [{"ma": "TCVN 9001:2020", "trang_thai": "con_hieu_luc", "can_cu": "thử", "nguoi": "A", "ngay": "2026-01-01"}]}), encoding="utf-8")
    chi_muc.trang_thai(c, ch)
    xet("Chỉ hieu_luc.json mới đặt được CÒN HIỆU LỰC", c.execute("SELECT trang_thai FROM tai_lieu WHERE ma='TCVN 9001:2020'").fetchone()[0] == "con_hieu_luc")
    xet("PDF gốc không đổi nội dung và giờ sửa", bam_het(tam) == truoc)
    # mới / đổi / mất
    tao_pdf(pdf / "cũ.pdf", [CU[0], CU[1][:-1] + ["2.1 Khoảng cách van không quá 5 m."]])
    (tam / "pdf" / "gạch.pdf").rename(tam / "gạch.pdf")
    tao_pdf(tam / "pdf" / "thêm.pdf", [["TCVN 9003:2022", "1 Phạm vi áp dụng", "1.1 Tài liệu thêm sau.", "x" * 60]])
    q = kho.quet(c, ch["thu_muc_pdf"], ghi=False)
    xet("Phát hiện 1 mới, 1 đổi, 1 mất", [len(q[x]) for x in ("moi", "doi", "mat")] == [1, 1, 1], str(q))
    cap_nhat()
    r = k.tim("khoảng cách van", gom_cu=True)
    xet("Nội dung đổi được cập nhật, bản cũ không còn hiện", "5 m" in r and "7 m" not in r)
    xet("Tài liệu đã rời thư mục không còn được tra", "9002" not in k.liet_ke())
    c.close()
    shutil.rmtree(tam, ignore_errors=True)


def thu_so_ocr():
    for doc, cu, dung in (("14.13", (1, 4, 12), (1, 4, 13)), ("317", (3, 16), (3, 17)), ("31 24", (3, 1, 2, 3), (3, 1, 2, 4)),
                          ("5.1.32.1 Thời gian", (5, 1, 3, 2), (5, 1, 3, 2, 1)), ("242 Kết cấu", (2, 1, 1), (2, 1, 2)),
                          ("3.17", (3, 16), None), ("50", (4, 1, 5), None), ("2025 Năm ban hành", (4, 1), None), ("14.13 mm", (1, 4, 12), None)):
        r = cd._sua_so_ocr(doc, cu)
        xet(f"Số điều OCR '{doc}' sau {'.'.join(map(str, cu))}", (r and r[0]) == dung, str(r))
    r = cd._sua_so_ocr("3.3", (3, 8), lambda c: c == (3, 10))
    xet("Số đọc sai được suy khi điều sau xác nhận", r is not None and r[0] == (3, 9))
    xet("Không suy khi điều sau không xác nhận", cd._sua_so_ocr("3.3", (3, 8)) is None)


# (câu hỏi, giới hạn tài liệu, mã phải có, điều/bảng phải có, chữ phải có) – đáp án đã đối chiếu với trang PDF
CAU_HOI = json.loads((Path(__file__).parent / "cau_hoi_tieu_chuan.json").read_text(encoding="utf-8")) \
    if (Path(__file__).parent / "cau_hoi_tieu_chuan.json").exists() else {"tim": [], "dieu": []}


def thu_dau_ocr():
    for sai, dung in (("Đồi với TẰNG HẦM", "Đối với TẦNG HẦM"), ("bồ trí trên mặt đắt vả cung cắp điện", "bố trí trên mặt đất và cung cấp điện"),
                      ("lồi ra, khoảng cách tồi thiểu", "lối ra, khoảng cách tối thiểu")):
        xet(f"Sửa dấu OCR '{sai}'", cd.sua_dau_ocr(sai) == dung, cd.sua_dau_ocr(sai))
    s = "đồi núi, đắt tiền, lỗi báo cháy, hỏa táng, 1 000 m?, 10 mồ, 25 L/s"
    xet("Không đụng chữ đúng, số và đơn vị", cd.sua_dau_ocr(s) == s, cd.sua_dau_ocr(s))


def thu_bo_nho():
    """Mô hình chỉ nạp khi tra cứu, nghỉ thì trả bộ nhớ, tra lại cho kết quả y hệt."""
    k = cong_cu.KhoTieuChuan()
    k.quet_luc, k.NGHI_GIAY = time.time() + 9999, 2
    h = "đầu phun sprinkler phải cách trần bao nhiêu"
    xet("Mở công cụ chưa nạp mô hình", k.tk.mo_hinh is None)
    a = k.tim(h)
    xet("Tra cứu thì nạp mô hình", k.tk.mo_hinh is not None)
    for _ in range(3):                                          # tra liên tục thì không bị giải phóng giữa chừng
        time.sleep(1.2)
        k.tim(h)
    xet("Đang dùng thì giữ mô hình", k.tk.mo_hinh is not None)
    time.sleep(3.5)
    xet("Nghỉ thì giải phóng mô hình", k.tk.mo_hinh is None and k.tk.V is None)
    xet("Tra lại sau khi giải phóng: kết quả y hệt", k.tim(h) == a)


async def thu_kho():
    from mcp import Client, StdioServerParameters
    async with Client(StdioServerParameters(command=sys.executable, args=[str(GOC / "server.py")])) as cl:
        async def goi(ten, **kw):
            r = await cl.call_tool(ten, kw)
            return " ".join(x.text for x in r.content if x.type == "text"), r

        ten = {t.name for t in (await cl.list_tools()).tools}
        can = {"search_standards", "get_clause", "get_pdf_page", "list_standards", "reindex_standards"}
        xet("Có đủ 5 công cụ tiêu chuẩn", can <= ten, f"{len(ten)} công cụ")
        s, _ = await goi("reindex_standards", che_do="tien_do")
        td = json.loads(s)
        xet("Kho đã lập xong, có embedding", td["trang_thai"] == "xong" and td["embedding"] > 0.95 * td["doan"], s[:200])
        top1 = top5 = top8 = 0
        for q in CAU_HOI["tim"]:
            t = time.time()
            s, r = await goi("search_standards", cau_hoi=q["hoi"], tai_lieu=q.get("tai_lieu", ""))
            muc = re.split(r"\n\n(?=\d+\. \[)|^(?=1\. \[)", s, flags=re.M)
            vt = next((i for i, m in enumerate([m for m in muc if re.match(r"\d+\. \[", m)], 1)
                       if any(x in m.split("\n")[0] for x in q["noi"]) and (q["co"] in re.sub(r"\s+", " ", m) or f"Điều {q.get('dieu')}" in m.split("\n")[0])), None)
            top1 += vt == 1
            top5 += vt is not None and vt <= 5
            top8 += vt is not None
            print(f"    {'hạng ' + str(vt) if vt else 'TRƯỢT':8} {time.time() - t:4.1f}s  {q['hoi']}", flush=True)
        n = len(CAU_HOI["tim"])
        xet("Tìm đúng điều trong 5 kết quả đầu (≥85%)", n > 0 and top5 >= 0.85 * n, f"hạng 1: {top1}/{n}, trong 5: {top5}/{n}")
        xet("Tìm đúng điều trong số kết quả mặc định (≥95%)", n > 0 and top8 >= 0.95 * n, f"{top8}/{n}")
        for q in CAU_HOI["dieu"]:
            s, r = await goi("get_clause", tai_lieu=q["tai_lieu"], dieu=q["dieu"])
            s1 = re.sub(r"\s+", " ", s)
            xet(f"get_clause {q['tai_lieu']} – {q['dieu']}", not r.is_error and all(x in s1 for x in q["co"]) and f"trang {q['trang']}" in s1, "" if all(x in s1 for x in q["co"]) else s1[:300])
        for tl, d in (("TCVN 7336:2021", "B.2.4"), ("TCVN 7336:2021", "B.2.5"), ("TC 5687-ThongGio.DHKK-BanHanh.21022024.pdf", "6.11.8"), ("QCVN 10:2025/BCA", "H.1.3.4")):
            s, r = await goi("get_clause", tai_lieu=tl, dieu=d)
            xet(f"Công thức {tl} {d}: buộc đọc trên ảnh trang", not r.is_error and "CÔNG THỨC:" in s, s[:150])
        s, r = await goi("get_clause", tai_lieu="QCVN 10:2025/BCA", dieu="Bảng A.3")
        xet("Bảng trên trang scan: cấm dùng số từ chữ OCR", not r.is_error and "BẢNG TỪ OCR" in s and "4 000" not in s and "Đã ẩn chữ OCR" in s, s[:150])
        xet("Bảng scan: gửi kèm ảnh trang gốc, dưới 1 MB", sum(x.type == "image" for x in r.content) == 3 and sum(len(x.data) for x in r.content if x.type == "image") < 950_000,
            f"{[len(x.data) // 1024 for x in r.content if x.type == 'image']} KB")
        s, r = await goi("get_pdf_page", tai_lieu="QCVN 10:2025/BCA", trang=34, kem_anh=False)
        xet("Trang scan có bảng: luôn trả ảnh, không trả chữ OCR", any(x.type == "image" for x in r.content) and "4 000 m" not in s, s[-200:])
        s, r = await goi("search_standards", cau_hoi="gian phòng nào phải trang bị hệ thống báo cháy và chữa cháy tự động", tai_lieu="QCVN 10:2025/BCA")
        xet("Tìm trúng bảng scan thì kèm một ảnh", "Đã ẩn chữ OCR" in s and sum(x.type == "image" for x in r.content) <= 1, f"{sum(x.type == 'image' for x in r.content)} ảnh")
        for tl, nhan in (("TCVN 5738:2021", "THAY THẾ"), ("QCVN 06:2021/BXD", "THAY THẾ"), ("QCVN 06:2010/BXD", "BẢN CŨ"), ("TCVN 7336:2021", "CHƯA XÁC MINH"),
                         ("QCVN 04:2021/BXD", "SỬA ĐỔI"), ("TC 5687-ThongGio.DHKK-BanHanh.21022024.pdf", "THAY THẾ")):
            s, _ = await goi("list_standards", loc=tl)
            xet(f"Hiệu lực {tl}: {nhan}", nhan in s.upper(), s[:200])
        ngoai = ["lương tối thiểu vùng của người lao động", "cấp phối bê tông mác 300 dùng xi măng PCB40", "thuế giá trị gia tăng vật tư",
                 "chiều sâu chôn cọc khoan nhồi", "bán kính cong đường sắt cao tốc", "liều lượng thuốc kháng sinh cho trẻ em"]
        lot = [h for h in ngoai if not re.search("KHỚP YẾU|KHÔNG TÌM THẤY", (await goi("search_standards", cau_hoi=h))[0])]
        xet("Câu ngoài phạm vi kho bị cảnh báo (≥80%)", len(lot) <= 0.2 * len(ngoai), f"lọt: {lot}")
        nham = [q["hoi"] for q in CAU_HOI["tim"] if "KHỚP YẾU" in (await goi("search_standards", cau_hoi=q["hoi"]))[0]]
        xet("Câu trong phạm vi không bị cảnh báo nhầm", not nham, str(nham))
        s, r = await goi("get_clause", tai_lieu="TCVN 7336:2021", dieu="99.9")
        xet("Điều không có thật bị từ chối", r.is_error and "Không suy đoán" in s)
        s, r = await goi("get_pdf_page", tai_lieu="TCVN 7336:2021", trang=10)
        anh = [x for x in r.content if x.type == "image"]
        xet("get_pdf_page trả ảnh và chữ", len(anh) == 1 and "Bảng 1" in s, f"{len(anh[0].data) * 3 // 4096 if anh else 0} KB")
        s, _ = await goi("list_standards")
        xet("list_standards tách tài liệu cũ, dự thảo, chưa xác minh", all(x in s for x in ("CHƯA XÁC MINH", "BỊ THAY THẾ", "DỰ THẢO")))
        s, r = await goi("reindex_standards")
        xet("reindex_standards khi không có gì mới", not r.is_error, s[:160])
        for _ in range(60):                                     # tắt máy chủ giữa chừng thì kho bị ghi là "bi_ngat"
            td = json.loads((await goi("reindex_standards", che_do="tien_do"))[0])
            if not td["dang_chay"]:
                break
            await asyncio.sleep(1)
        xet("Quét xong, kho ở trạng thái sẵn sàng", td["trang_thai"] == "xong", td["trang_thai"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--chi-kho" not in sys.argv:
        thu_so_ocr()
        thu_dau_ocr()
        thu_gia()
    if "--kho" in sys.argv or "--chi-kho" in sys.argv:
        thu_bo_nho()
        asyncio.run(thu_kho())
    print("KẾT QUẢ:", "ĐẠT" if not HONG else f"{len(HONG)} lỗi")
    sys.exit(1 if HONG else 0)
