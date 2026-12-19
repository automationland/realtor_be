# Kiểm thử map và tiện ích — 14/12/2026

Môi trường API: http://127.0.0.1:8841.

## Kết quả thực tế

- Tìm `nhà ở hoàn kiếm hà nội`, limit=3: API trả một tin Meeyland, `coordinates: null`, địa chỉ chỉ là khu vực. Chưa thể ghim vị trí cấp căn hoặc tính khoảng cách từ căn này. Không thay tọa độ bằng tâm quận.
- `/api/v1/nearby?lat=21.0235&lng=105.844&per_category=3`: trả tiện ích có tọa độ, khoảng cách trong bán kính 3.000 m. Ví dụ Đại học Mỹ thuật Việt Nam 219 m, Bệnh viện Mắt Trung ương 876 m, Vườn hoa Cửa Nam 517 m. Nguồn dự phòng Nominatim, danh sách có thể chưa đầy đủ.
- Điểm trên là điểm kiểm thử độc lập, không phải tọa độ xác minh của tin Meeyland.
- `/api/v1/nearby/route?lat=21.0235&lng=105.844&poi_id=1126&mode=walk`: HTTP thành công, điểm xuất phát đúng tọa độ yêu cầu, đích Bệnh viện Mắt Trung ương; đường đi 1.196 m, 958 giây, chim bay 878 m, có path, provider osrm. Khoảng cách chim bay của API tiện ích dùng PostGIS nên có thể chênh vài mét so với công thức cầu của routing.

## Sửa frontend

- Đặt căn đang chọn làm ngữ cảnh trước khi tải chi tiết/tiện ích; xóa tuyến, tiện ích và lựa chọn điểm đến cũ khi đổi căn, kể cả đổi sang tin không có tọa độ.
- Không dùng căn khác để tính tiện ích khi căn đang chọn thiếu tọa độ.
- Chặn phản hồi tiện ích tải chậm từ thẻ/căn trước vẽ lại bản đồ.
- “Hiện tất cả tiện ích” liệt kê khoảng cách chim bay cho từng địa điểm trả về, tối đa 3 mỗi loại, thay vì chỉ địa điểm đầu tiên.
- Thẻ thiếu tọa độ giải thích rõ chưa ghim hoặc tính khoảng cách được.

## Kiểm thử tự động

`node --test tests/frontend/map_nearby.test.cjs tests/frontend/housing_intake.test.cjs tests/frontend/chat_routing.test.cjs`: 17 qua.

`node --check frontend/app.js`: qua.

`venv/Scripts/python.exe -m pytest tests/unit/housing/test_web_search_map_results.py -q -p no:cacheprovider`: 19 qua.

Kiểm thử frontend dùng môi trường DOM/map giả lập, kiểm tra chọn căn, dọn overlay, không mượn điểm xuất phát, phản hồi cũ, danh sách khoảng cách và tọa độ/nhãn marker tiện ích.

## Chưa xác nhận

Chưa kiểm tra trực quan trên browser: Playwright báo profile đang được sử dụng; CUA khởi tạo thất bại vì ổ C hết dung lượng (Free=0). Chưa xác nhận tile nền, vị trí marker trên màn hình, tương tác click và bố cục desktop/mobile. Không kết luận luồng map đã chạy end-to-end với một tin thật có tọa độ cấp căn.
