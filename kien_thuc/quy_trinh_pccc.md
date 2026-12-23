# Kiến thức và quy trình PCCC nội bộ

Tổng hợp từ các script và ghi chú đã kiểm chứng (`C:\AI_AutoCAD`). Số liệu TCVN chỉ có ở mục bố trí sprinkler, kèm số điều.

## Nguyên tắc
- Bản vẽ sinh ra là bản SƠ BỘ, không phải thiết kế PCCC chính thức; kỹ sư kiểm tra, tính thủy lực và thẩm duyệt.
- Không sửa, lưu đè hay đóng bản vẽ của người dùng. Làm trên bản sao, lưu ra tên mới.
- Không tự khẳng định đạt tiêu chuẩn. Số liệu tiêu chuẩn phải lấy từ tài liệu công ty cung cấp hoặc kỹ sư xác nhận.

## Quy trình vẽ
1. Đọc trạng thái: danh sách bản vẽ, đơn vị (INSUNITS = 4 là mm), số đối tượng.
2. Phòng mới: vẽ vào bản vẽ mới hệ mm. Bản vẽ có sẵn: tạo bản sao rồi đọc layer, block, vùng kín.
3. Vẽ, đọc ngược đối chiếu, rồi xem ảnh chụp. Số liệu đạt chưa có nghĩa là hình đẹp.
4. Có lỗi thì vẽ lại bằng tham số đúng, sau đó lưu và thống kê vật tư.

## Giả định bố trí sprinkler
- Phải hỏi nhóm nguy cơ phát sinh cháy (TCVN 7336:2021, Phụ lục A). Khoảng cách tối đa theo Bảng 1: 4000 mm với nhóm 1, 2, 3, 4.1; 3000 mm với nhóm 4.2, 5, 6, 7. Tối thiểu 1500 mm (Điều 5.2.22).
- Cách tường: tối đa nửa khoảng cách của Bảng 1 với tường K0, K1; 1200 mm với K2, K3 và loại khác (Điều 5.2.22).
- Tối đa 12 m² mỗi đầu phun (giả định, chưa đối chiếu quy chuẩn). Hiệu lực TCVN 7336:2021 trong kho chưa được xác minh.
- Hành lang: một hàng đầu phun, khoảng cách tối đa 3500 mm.
- Bước lưới thường dùng: 3000 x 3000 mm, canh giữa phòng.
- Trục chính nằm giữa hai hàng đầu phun; nhánh vuông góc với trục.
- Mái dốc hai phía: nhánh chạy theo chiều dốc, không vượt qua đỉnh mái; chiều dài thực nhân hệ số độ dốc.
- Trần 3,6 m: tim ống cách trần 300, tấm hắt nước cách trần 150 (giả định). Đầu quay xuống: ống đi trên trần 300.

## Cỡ ống theo số đầu phun
Chọn sơ bộ theo số đầu phun phía sau đoạn ống, KHÔNG thay cho tính thủy lực: 1 đầu DN25, 2 đầu DN32, 3–8 đầu DN50, 9–16 đầu DN65, trên 16 đầu DN100. Trục chính mặc định DN100.
Các bản mẫu cũ có quy ước khác: mạch vòng 1000 m² dùng 1–2 đầu DN25, 3 đầu DN32; phòng 100 m² dùng 2 đầu DN25, 4 đầu DN40, 8 đầu DN50, 16 đầu DN65.

## Họng nước vách tường
- Tâm họng cao 1250 mm so với sàn, ống DN50, bán kính phục vụ 20 m, mỗi điểm có 2 họng (giả định theo các bản mẫu).
- Bán kính tính theo đường thẳng, chưa xét vật cản và chiều dài cuộn vòi thực tế.
- Không đặt tủ trước cửa hoặc trên lối thoát nạn.

## Báo cháy và thoát nạn
- Đầu báo khói tối đa 50 m²/đầu; đầu báo nhiệt (phòng kỹ thuật) tối đa 25 m²/đầu (giả định).
- Nút nhấn, chuông, đèn báo cháy đặt thành cụm gần lối thoát.
- Đèn EXIT trên cửa thoát nạn; đèn sự cố dọc lối thoát.

## Điểm cần kỹ sư xác nhận
- Nguồn nước, lưu lượng, áp lực, đường kính ống, vị trí trụ đứng: tính toán thủy lực.
- Phòng có thiết bị điện: dùng sprinkler nước hay giải pháp khác.
- Kho: nhóm nguy cơ cháy, chiều cao kệ, mật độ phun.
- Ống xuyên tường: chèn bịt ngăn cháy, giới hạn chịu lửa của vách.
- Số lượng, loại, bán kính bảo vệ của tủ và bình chữa cháy.
- Vị trí tủ trung tâm báo cháy, nguồn dự phòng; chống cháy cho cáp.
- Lối thoát: chiều rộng, số người, chiều dài cho phép, chiều mở cửa.

## Layer
A-WALL tường; A-DOOR cửa; FP-MAIN-DNxx ống chính; FP-DNxx ống nhánh; FP-SPRINKLER đầu phun; FP-HYDRANT họng nước; FP-VALVE van; FP-TEXT chữ; FP-DIM kích thước; FP-LEGEND chú thích và bảng (không tính khối lượng); FA-* báo cháy; EV-* thoát nạn.

## Ký hiệu thiết bị
PC_SPRINKLER đầu phun; PC_HOSECAB tủ họng nước; PC_EXT bình chữa cháy; PC_GATE van chặn; PC_ALARMV van báo động; PC_FLOWSW công tắc dòng chảy; PC_DRAIN van xả; PC_CONN điểm nối nguồn; BC_SMOKE báo khói; BC_HEAT báo nhiệt; BC_MCP nút nhấn; BC_BELL chuông; BC_LAMP đèn báo cháy; BC_PANEL tủ trung tâm; TN_EXIT đèn EXIT; TN_EMLIGHT đèn sự cố.
