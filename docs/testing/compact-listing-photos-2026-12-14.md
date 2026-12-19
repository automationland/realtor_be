# Thẻ căn gọn và xem ảnh trong trang — 14/12/2026

Đã khởi động lại backend local tại http://127.0.0.1:8841 và kiểm thử trên tab Realtor trong Chrome của người dùng.

## Thay đổi

- Kết quả tìm kiếm là ba thẻ gọn: ảnh nhỏ, tiêu đề tối đa hai dòng, giá/thông số chính, trạng thái vị trí và nút Xem chi tiết. Không tự mở ba mô tả dài.
- Chi tiết chỉ hiện mô tả ngắn tối đa 120 ký tự. Xem mô tả mở/thu gọn phần trích đoạn còn lại.
- Bấm ảnh hoặc Xem ảnh mở hộp ảnh trong trang, giữ nguyên tab. Ảnh lớn giữ tỉ lệ; có nút trước/sau, bộ đếm và Esc để đóng.
- Giữ địa chỉ số nhà/ngõ Hà Nội được nêu rõ trong mô tả khi metadata chỉ có tên thành phố. Chưa có kết quả geocode cấp căn vẫn để coordinates=null.

## Thao tác quan sát trực tiếp

1. Tải lại trang, tìm nhà ở Hà Nội: ba kết quả gọn hiện với ảnh thật.
2. Chọn Xem chi tiết: mở đúng căn; địa chỉ 2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội được giữ.
3. Xem mô tả mở rộng, Esc đóng hộp ảnh hoạt động ở lượt kiểm tra trước.
4. Xem ảnh căn Hoàng Văn Thái: ảnh 1/4 tải được, nút tiếp chuyển sang ảnh 2/4 và nội dung ảnh thay đổi.
5. Lượt cuối mở ảnh căn Thụy Khuê: ảnh phòng khách 1/4 tải và hiển thị lớn trong trang. Để hộp ảnh này mở cho người dùng xem.

## Kiểm tra mã

- 19 kiểm thử frontend qua, gồm mô tả gọn, chuyển ảnh và khôi phục focus khi đóng.
- 21 kiểm thử vị trí backend qua, gồm địa chỉ ngõ nhiều cấp và không ghim khi geocoder không tìm được.
- node --check frontend/app.js và Ruff trên hai file Python liên quan: qua.

## Giới hạn còn lại

API thực đã trả đúng địa chỉ số nhà của hai tin Hà Nội nhưng geocoder chưa trả tọa độ cấp căn. Chưa thể xác nhận ghim căn và khoảng cách từ các tin này đến tiện ích. Không dùng tâm quận hoặc tọa độ kiểm thử để thay cho căn thật. Bản đồ nền vì vậy vẫn ở vùng mặc định.
