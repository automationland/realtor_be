# Kiểm thử tìm nhà — 14/12/2026

Môi trường: ứng dụng local tại http://127.0.0.1:8841/ui/.

## Lỗi đã sửa

- Frontend tự thêm “nhà hoặc căn hộ”, làm thay đổi ý định tìm nhà thành căn hộ.
- Chữ Đ viết hoa không được chuẩn hóa, khiến “Đổi khu vực” đi sai nhánh.
- Xóa ảnh có nguồn thuộc từng tin; chỉ đọc metadata ở một số trang nên bỏ mất tin hợp lệ.
- Không bóc tách tin riêng lẻ từ danh mục. Bộ đọc mới gắn URL, tiêu đề, mô tả và gallery trong cùng một thẻ; không ghép ảnh giữa các căn hoặc dùng avatar/ảnh footer.
- Ảnh thu nhỏ được lấy từ cổng tin thay vì bản gốc cùng ảnh. Ảnh Hoàn Kiếm có kích thước thực 526 × 315 bị bộ lọc cũ loại.
- Hiển thị lần lượt nhiều căn không có tọa độ đã ghi đè các thẻ trước đó.
- Có giá mỗi m² trong phần mô tả khiến tổng giá bị đọc sai.
- Giá/số phòng của trang danh mục có thể bị mang sang tin con; đã tách dữ liệu và thêm regression test.

## Kiểm thử tự động

```powershell
.\venv\Scripts\python.exe -m pytest tests/unit/housing tests/api/test_listing_search_routes.py -q
node --test tests/frontend/housing_intake.test.cjs
node --check frontend/app.js
```

Kết quả: **68 kiểm thử Python/backend/API và 6 kiểm thử frontend qua**. Ruff qua cho các file Python sửa trong đợt này. Có một cảnh báo deprecation sẵn từ FastAPI/Starlette TestClient, không gây lỗi kiểm thử.

Các regression test kiểm tra: tách khu vực, đổi thành phố, giữ ngân sách, giữ đúng ý định nhà/căn hộ, ràng buộc quận, không mượn ảnh căn khác, không dùng ảnh avatar/footer, không giả tọa độ, không mang giá danh mục sang căn riêng, trả HTTP 502 khi nguồn lỗi.

## Kiểm tra trực tiếp trên trình duyệt

| Thao tác | Kết quả quan sát |
| --- | --- |
| “tôi muốn tìm 1 số căn nhà ở hà nội” | 3 thẻ riêng biệt; giá 6,7 tỷ, 12,5 tỷ, 22,5 tỷ; ảnh bìa đều tải được, kích thước 960×1280, 1448×1086, 1600×552 |
| Tiếp “nhà ở hoàn kiếm hà nội” | 1 thẻ nhà từ Meeyland, giá trong tin 1,36 tỷ; ảnh tải được 526×315; kết quả Hà Nội trước đó được thay thế |
| Bấm “Đổi khu vực” | Hỏi khu vực mới và đưa ra lựa chọn; không dùng chữ “Đổi khu vực” làm yêu cầu tìm nhà |
| Console | Không có lỗi JavaScript trong các luồng trên |

## Giới hạn của kết quả

Các số lượng và giá trên là dữ liệu nguồn công khai tại thời điểm kiểm tra, không phải dữ liệu mẫu và không bảo đảm còn bán. Bộ lọc kỹ thuật kiểm tra ảnh tải được, kích thước và liên kết với tin; không chứng minh tình trạng pháp lý hoặc xác thực nội dung ảnh bằng kiểm tra thực địa. Các tin chưa có tọa độ cấp căn vẫn hiện trong danh sách và không được gán ghim giả trên bản đồ. Các luồng khác của toàn dự án chưa nằm trong phạm vi kiểm thử này.
