# MCP Server AutoCAD PCCC – cài đặt và sử dụng

Kết nối Claude Desktop với AutoCAD 2021/2022 trên cùng một máy Windows. Server là tiến trình Python cục bộ do Claude Desktop tự bật (stdio): không cần thuê máy chủ, không mở cổng mạng, không cần khóa API. Chỉ cần tài khoản Claude đang dùng.

> Bản vẽ sinh ra là **bản sơ bộ**. Cỡ ống chọn theo số đầu phun, chưa tính thủy lực; các giới hạn mặc định là giả định. Kỹ sư PCCC phải kiểm tra trước khi sử dụng.

## 1. Cài trên máy khác

**Cần có:** Windows 10/11, AutoCAD 2021 hoặc 2022 bản đầy đủ (không phải LT), Claude Desktop đã mở ít nhất một lần, Python 3.14 64-bit (tối thiểu 3.12) (python.org, chọn "Add python.exe to PATH").

1. Trên máy này, tạo gói:
   ```powershell
   python D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\dong_goi.py
   ```
   File zip nằm trong `D:\PCCC_AI_SYSTEM\outputs`, đã gồm kho tiêu chuẩn (chữ, kết quả OCR, embedding), sổ hiệu lực, mô hình chạy cục bộ và tài liệu gốc (PDF, Word). Mọi máy dùng cùng một gói và cùng một lệnh cài. Muốn gói nhỏ chỉ có công cụ AutoCAD: thêm `--khong-kho`.
2. Chép sang máy mới và giải nén vào chỗ cố định, ví dụ `C:\PCCC\autocad_pccc`. Sau khi cài không di chuyển thư mục này; nếu di chuyển thì chạy lại bộ cài.
3. Chạy bộ cài (không cần quyền Administrator):
   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\PCCC\autocad_pccc\cai_dat.ps1
   ```
   Bộ cài tạo môi trường Python riêng, đối chiếu đủ file, tải thư viện đúng phiên bản trong `requirements_khoa.txt` từ PyPI, chạy kiểm thử, **sao lưu** rồi thêm mục `autocad-pccc` vào cấu hình Claude Desktop. Các mục khác giữ nguyên.
4. Thoát hẳn Claude Desktop (biểu tượng ở khay hệ thống > Quit), mở lại.
5. Mở AutoCAD, rồi hỏi Claude: *"Kiểm tra kết nối AutoCAD"*.

**Kho tiêu chuẩn kèm trong gói:** cài xong là tra cứu và xem được ảnh trang gốc, không OCR lại. PDF nằm ở `du_lieu_tieu_chuan\pdf`. Khi có tài liệu hoặc kết luận hiệu lực mới, cập nhật trên máy gốc rồi đóng gói và phát lại cho mọi máy; thêm riêng ở từng máy sẽ làm các máy khác nhau. Tài liệu tiêu chuẩn có bản quyền, chỉ dùng nội bộ.

**Máy không có Internet:** trên máy có mạng, cùng phiên bản Python, tải thư viện rồi chép kèm:
```powershell
python -m pip download -r D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\requirements_khoa.txt -d D:\goi
```
```powershell
powershell -ExecutionPolicy Bypass -File C:\PCCC\autocad_pccc\cai_dat.ps1 -GoiCucBo D:\goi
```

**Gỡ:** chạy bộ cài với `-Go`. Bản vẽ và file sao lưu vẫn còn.

**Khôi phục cấu hình cũ:** thoát Claude Desktop, chép file trong `backup_cau_hinh` đè lên file cấu hình. Xem vị trí file cấu hình bằng `python cau_hinh_claude.py --xem`.

## 2. Cách dùng

Ví dụ câu lệnh cho Claude:
- *"Vẽ phòng 24 x 15 m cao 3,6 m, nhóm nguy cơ cháy 2, sprinkler bước 3 m, 2 họng nước mỗi điểm, lưu tên Kho_A."*
- *"Đọc D:\DuAn\tang1.dwg, liệt kê layer và các phòng. Chưa vẽ gì."*
- *"Làm trên bản sao của D:\DuAn\tang1.dwg: bố trí sprinkler nhóm nguy cơ cháy 1 cho các phòng trên layer PHONG, rồi thống kê vật tư ra Excel."*

**Nhóm nguy cơ phát sinh cháy là bắt buộc** khi bố trí sprinkler (1, 2, 3, 4.1, 4.2, 5, 6, 7 theo TCVN 7336:2021, Phụ lục A). Tường mặc định là K0-K1; tường K2, K3 thì nói rõ để giới hạn cách tường 1,2 m.

| Công cụ | Việc |
|---|---|
| `cad_trang_thai` | Kiểm tra kết nối, bản vẽ đang mở |
| `cad_doc_ban_ve` | Tóm tắt; liệt kê chữ, block, đường, vùng kín |
| `cad_chuan_bi_ban_ve` | Bản vẽ mới, hoặc bản sao của file gốc |
| `cad_ve` | Theo lô: layer, đường, đa tuyến, tròn, cung, chữ, block, kích thước |
| `cad_chup_anh` | Claude tự xem hình |
| `cad_luu_ban_ve` | Lưu file mới, trùng tên thì thêm `_v2`, `_v3` |
| `pccc_ve_phong_hoan_chinh` | Một lần gọi ra cả bản vẽ, bảng khối lượng, CSV |
| `pccc_bo_tri_sprinkler` | Nhiều phòng một lần: đầu phun, trục, nhánh, mã số |
| `pccc_ve_duong_ong` | Nhiều tuyến ống theo DN |
| `pccc_thong_ke_vat_tu` | Đếm thiết bị, đo ống, xuất CSV, vẽ bảng |
| `pccc_kiem_tra` | Khoảng cách, vùng hở, nối ống, chữ đè |
| `pccc_ve_ban_mau` | 5 bản mẫu từ script cũ (có mạch vòng 1000 m², mặt cắt) |
| `pccc_tra_cuu` | Tra quy trình và tài liệu nội bộ |
| `search_standards` | Tìm trong tiêu chuẩn, quy chuẩn; trả về đoạn trích kèm tài liệu, điều, trang, hiệu lực |
| `get_clause` | Đọc nguyên văn một điều, bảng hoặc phụ lục |
| `get_pdf_page` | Xem ảnh và chữ của trang PDF gốc để đối chiếu |
| `list_standards` | Liệt kê tài liệu theo trạng thái hiệu lực |
| `reindex_standards` | Cập nhật kho, xem tiến độ |

## 2b. Kho tiêu chuẩn

- **Thêm tài liệu:** chép PDF vào `C:\AI_AutoCAD\standards` (kể cả thư mục con). Server tự phát hiện khi khởi động và khi tra cứu (cách nhau ít nhất 1 phút), rồi xử lý ở nền. File không đổi thì không xử lý lại. Chỉ nhận PDF: file Word phải xuất sang PDF.
- **Tài liệu gốc** chỉ được đọc. Chỉ mục nằm ở `knowledge\tieu_chuan\chi_muc`.
- **Hiệu lực:** mọi tài liệu mặc định là "chưa xác minh". Phần mềm chỉ tự đánh dấu *đã bị thay thế* khi chính tài liệu trong kho ghi như vậy, *bản cũ* khi kho có bản năm mới hơn cùng số hiệu, và *dự thảo*. Khi đã tra cứu hiệu lực, người phụ trách ghi vào `knowledge\tieu_chuan\hieu_luc.json`; hướng dẫn nằm trong file.
- **Bảng trên trang scan** không trả số bằng chữ (OCR hay sai số, mất hàng): công cụ gửi kèm ảnh trang gốc để đọc. Lỗi dấu OCR thường gặp ("tằng" thay cho "tầng") được tự sửa; số và đơn vị giữ nguyên như OCR đọc.
- **Bộ nhớ:** mô hình tìm kiếm (khoảng 400 MB) chỉ nạp khi tra cứu và tự giải phóng sau 10 phút không dùng, nên câu tra đầu tiên chờ thêm khoảng 2 giây.
- **File Word** (.doc, .docx) phải lưu thành PDF cùng tên, đặt cạnh file gốc thì mới được lập chỉ mục.
- **Trang scan** được OCR nên có thể sai chữ, sai số. Kết quả luôn ghi "OCR"; phải xem ảnh trang trước khi dùng số liệu. Bảng có ô gộp và công thức cũng vậy.
- **Số điều trên trang scan** đôi khi bị OCR mất dấu chấm ("14.13" thay cho 1.4.13). Phần mềm khôi phục theo thứ tự điều và ghi rõ `[số điều suy theo thứ tự, OCR đọc là '…']`. Nếu không chắc chắn thì không suy; `get_clause` sẽ chỉ ra trang cần xem.
- **Chữ gạch ngang** trong bản tổng hợp (nội dung cũ) được tách riêng, không lẫn vào điều đang dùng.

Tra từ dòng lệnh, không cần Claude Desktop:
```powershell
D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\.venv\Scripts\python.exe D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\tra_cuu.py tim "khoảng cách đầu phun đến trần"
```
Chạy cập nhật tay, xem tiến độ trực tiếp (ngắt giữa chừng rồi chạy lại sẽ làm tiếp):
```powershell
D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\.venv\Scripts\python.exe D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\lap_chi_muc.py
```

## 3. Tùy chỉnh: `cau_hinh.json`

Sửa xong thì khởi động lại Claude Desktop.

| Khóa | Ý nghĩa |
|---|---|
| `thu_muc_xuat` | Nơi duy nhất MCP ghi bản vẽ, CSV và nhật ký `nhat_ky_mcp.log` |
| `thu_muc_kien_thuc` | Thư mục tài liệu `.md`/`.txt` (UTF-8) cho `pccc_tra_cuu`. PDF tiêu chuẩn thì dùng mục `tieu_chuan` |
| `tieu_chuan` | `thu_muc_pdf`: nơi chứa PDF; `chi_muc`: file chỉ mục; `hieu_luc`: sổ xác minh; `tien_trinh`: số tiến trình OCR |
| `thu_muc_block` | Thư mục block công ty; `VAN_BUOM.dwg` được chèn bằng tên `VAN_BUOM` |
| `o_mang_cho_phep` | Thư mục mạng được đọc, ví dụ `["\\\\server\\duan"]` |
| `block_cong_ty` | Gán block của công ty để thống kê, ví dụ `{"DP_HUONG_XUONG": "PC_SPRINKLER", "VAN_BUOM": "Van bướm"}` |

Trong JSON, mỗi dấu `\` phải viết thành `\\`.

## 4. An toàn dữ liệu

- MCP chỉ sửa bản vẽ do chính nó tạo và nằm trong `thu_muc_xuat`. Bản vẽ người dùng đang mở bị từ chối sửa và lưu.
- File gốc chỉ được đọc; muốn làm tiếp thì MCP tạo bản sao. Mỗi lần lưu ra một file mới. Không có công cụ xóa file.
- Không có công cụ chạy lệnh hệ thống, dòng lệnh AutoCAD, LISP hay macro.
- **Server chạy cục bộ, nhưng nội dung Claude đọc được (chữ trong bản vẽ, số liệu, ảnh chụp) sẽ gửi tới Claude như mọi cuộc trò chuyện.** Cần được công ty cho phép trước khi dùng với bản vẽ thật.

## 5. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Claude không thấy công cụ | Thoát hẳn Claude Desktop rồi mở lại; chạy `python cau_hinh_claude.py --xem`. Nếu mục `autocad-pccc` bị mất, thoát Claude Desktop trước rồi chạy `--cai` |
| "Không tìm thấy AutoCAD đang mở" | Mở AutoCAD. AutoCAD và Claude Desktop phải cùng mức quyền: đừng chạy riêng một bên bằng "Run as administrator" |
| "AutoCAD đang bận" | Nhấn ESC, đóng hộp thoại đang mở |
| Vẽ chậm dần | Đóng bớt bản vẽ đang mở, hoặc nhờ Claude "lưu rồi đóng". Tham khảo trên máy đã thử: phòng 24 x 15 m khoảng 13 giây, 40 x 25 m khoảng 20 giây |
| Khối lượng thiếu | Xem `block_chua_nhan_dien`, bổ sung `block_cong_ty`; xem `layer_ong_bo_qua` (layer bị coi là ống hệ khác), nói rõ cỡ để tính; layer ống không ghi DN thì nói rõ cỡ cho Claude |
| Số đo lệch 25,4 hoặc 1000 lần | Bản vẽ không dùng đơn vị mm; kiểm tra lệnh `UNITS` |

Tự kiểm thử (thay `python` bằng `.venv\Scripts\python.exe` trên máy cài bằng bộ cài):
```powershell
python D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\tests\test_don_vi.py
```
```powershell
python D:\PCCC_AI_SYSTEM\mcp\autocad_pccc\tests\test_autocad.py --cad
```

## 6. Giới hạn hiện tại

- Bố trí tự động chỉ cho phòng chữ nhật song song trục X/Y; chưa xét cột, dầm, vật cản, phòng xoay.
- Họng nước tính theo đường thẳng, đặt trên hai tường song song trục chính.
- Bản vẽ một phòng chưa có mặt cắt; mặt cắt chỉ có trong các bản mẫu.
- Thống kê chỉ đọc ModelSpace, không đọc bên trong xref và block lồng nhau.
- Các công cụ vẽ chưa tự lấy thông số từ kho tiêu chuẩn: Claude tra cứu rồi truyền thông số, kỹ sư xác nhận.
- Kho không kết nối Internet nên không tự biết tài liệu còn hiệu lực hay không.
