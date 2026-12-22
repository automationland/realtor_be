# Hiển thị map và tiện ích — 14/12/2026

## Sửa luồng

- Khi không tìm được số nhà, tra riêng đường có tên trong địa chỉ tin. Chỉ nhận đối tượng highway đúng tên đường và thành phố; loại shop, đường/ngõ tên gần giống và tâm địa giới.
- Kết quả này mang precision=street, giữ tách biệt với address và approximate. Ghim màu vàng và thông tin thẻ nêu rõ là điểm tham chiếu trên đường, chưa xác định số nhà. Khoảng cách tiện ích gần đúng từ điểm tham chiếu, không phải khoảng cách đã xác minh từ căn.
- Frontend hiển thị cả address và street; vẫn không ghim approximate chung chung. Tự chọn kết quả có vị trí đầu tiên để tải tiện ích. Chọn căn khác xóa tuyến/tiện ích cũ.
- Tiện ích gần nhất mỗi loại tự hiện trên map và có khoảng cách; nhãn đặt khoảng cách trước tên để không bị cắt mất số. Có thể bấm loại tiện ích để chỉ đường.

## Quan sát trực tiếp trên Chrome của người dùng

- Tìm nhà ở Hà Nội: hai điểm theo đường xuất hiện (Thụy Khuê và Hoàng Văn Thái). Tin Tây Mỗ chỉ có địa chỉ Hà Nội vẫn không ghim.
- Tự chọn Thụy Khuê: ghim vàng có nhãn 12,5 tỷ · gần đúng. Bản đồ chuyển tới Hà Nội.
- Nguồn Overpass timeout/504; nguồn dự phòng Nominatim trả danh sách. Icon tiện ích hiện trên map, thẻ có: trường 518 m, mầm non 440 m, đại học 913 m, bệnh viện theo phân loại OSM 586 m, chợ 430 m, siêu thị 1,7 km, công viên 2,3 km. Dữ liệu OSM có thể thiếu/sai tên hoặc phân loại.
- Bấm trường gần nhất: vẽ được tuyến đường, nhãn 1,3 km / khoảng 4 phút xe máy/ô tô; API route trả HTTP 200.
- Chọn thẻ căn Hoàng Văn Thái trên dải map: địa chỉ và điểm xuất phát đổi đúng; tuyến cũ biến mất, trạng thái tiện ích chuyển sang tải mới.
- Tiện ích của Hoàng Văn Thái tải xong và thay đúng trên map: trường Nguyễn Trãi 764 m, Viện Y học Phòng không - Không quân 375 m, Artemis 491 m, chợ Khương Thượng 1,2 km. Để nguyên màn hình kết quả này cho người dùng xem.

## Kiểm tra mã

73 kiểm thử Python/housing/API và 19 kiểm thử frontend qua. Ruff trên các file Python liên quan, node --check và git diff --check qua (có cảnh báo chuyển LF/CRLF).

## Giới hạn

Đây là điểm tham chiếu theo đường, chưa phải tọa độ xác minh số nhà. Nguồn tiện ích dự phòng có thể không đầy đủ; lần tra mới có thể phải chờ vài chục giây nếu Overpass lỗi. Không dùng kết quả này như dữ liệu địa chính hoặc khoảng cách từ căn đã đo thực tế.
