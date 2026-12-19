# Kiểm thử phạm vi tìm nhà và truy xuất nguồn — 14/12/2026

Đã chạy 15 ca API thực tại http://127.0.0.1:8841, gồm 5 tỉnh/thành và các cấp quận/huyện, phường/xã, thị trấn; thêm một ca ngân sách/số phòng.

- 7 ca có kết quả, 8 ca chưa có tin đủ chứng cứ/tiêu chí.
- Tổng 17 tin trả về; 0 ca có lỗi khi đối chiếu URL, trích đoạn, địa bàn, loại nhà và ảnh theo dữ liệu nguồn đã lưu.
- Một ca xã Đức Trọng ban đầu lỗi nguồn HTTP 502; thử lại thành công. Bản ghi trước và sau đều được giữ.
- 105 kiểm thử Python/housing/API và 25 kiểm thử frontend qua; Ruff và kiểm tra cú pháp JavaScript qua.

| Yêu cầu | HTTP | Số tin | Số có tọa độ | Kết luận truy xuất |
|---|---:|---:|---:|---|
| Hà Nội | 200 | 3 | 1 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| Đà Nẵng | 200 | 3 | 0 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| tỉnh Đồng Nai | 200 | 0 | 0 | Chưa bóc tách được tin riêng đủ trường từ nguồn |
| tỉnh Lâm Đồng | 200 | 3 | 0 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| tỉnh Quảng Ninh | 200 | 0 | 0 | Chưa bóc tách được tin riêng đủ trường từ nguồn |
| quận Hoàn Kiếm, Hà Nội | 200 | 0 | 0 | 6 ứng viên thiếu chứng cứ đúng địa bàn |
| quận Hải Châu, Đà Nẵng | 200 | 0 | 0 | 6 ứng viên thiếu chứng cứ đúng địa bàn, 1 ứng viên thiếu ảnh riêng |
| huyện Đức Trọng, tỉnh Lâm Đồng | 200 | 3 | 0 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| phường Phương Liệt, Hà Nội | 200 | 1 | 1 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| phường Hòa Xuân, Đà Nẵng | 200 | 1 | 0 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| xã Long Đức, tỉnh Đồng Nai | 200 | 0 | 0 | Chưa bóc tách được tin riêng đủ trường từ nguồn |
| xã Hiệp An, tỉnh Lâm Đồng | 200 | 0 | 0 | 5 ứng viên thiếu chứng cứ đúng địa bàn |
| xã Đức Trọng, tỉnh Lâm Đồng | 200 | 3 | 0 | Có URL và chứng cứ địa bàn trong nội dung nguồn |
| thị trấn Liên Nghĩa, huyện Đức Trọng, tỉnh Lâm Đồng | 200 | 0 | 0 | 8 ứng viên thiếu chứng cứ đúng địa bàn |
| phường Phương Liệt, Hà Nội, dưới 3 tỷ, 2 phòng ngủ | 200 | 0 | 0 | 1 ứng viên thiếu chứng cứ đúng địa bàn, 1 ứng viên không đủ ngân sách/số phòng, 1 ứng viên thiếu ảnh riêng |

## Sửa đã thực hiện

- Giữ toàn bộ chuỗi địa bàn sau dấu phẩy; chuẩn hóa tỉnh, quận/huyện, phường/xã, thị trấn và cách viết tắt.
- Giữ tỉnh/thành từ ngữ cảnh khi thu hẹp sang phường/xã; hỏi lại tỉnh/thành nếu tên địa phương còn mơ hồ.
- Theo tối đa hai trang danh mục được cho phép đến tin riêng; không lấy ảnh bìa danh mục làm ảnh căn.
- Cho phép một lượt tìm ứng viên ở tỉnh/thành cha khi nguồn chi tiết rỗng; vẫn đối chiếu toàn bộ phường/xã được yêu cầu trước khi trả tin.
- Loại tin chỉ bán đất khi yêu cầu tìm nhà. Đưa trần giá và số phòng vào truy vấn và kiểm tra lại bằng quy tắc.
- API lưu khu vực, các truy vấn đã thử, tiêu chí, lý do loại ứng viên, URL và trích đoạn nguồn. Chi tiết căn có mục “Đối chiếu khu vực và nguồn tin”.
- Tin đúng khu vực có ảnh nhưng chưa có tọa độ xem được trong mục riêng trên map; không gán ghim giả.

## Kiểm tra giao diện

Tìm phường Phương Liệt, Hà Nội: truy xuất được một tin Hoàng Văn Thái. Lượt đầu mở được tin từ mục chưa có tọa độ trên map. Lượt cuối thấy một ghim tham chiếu trên đường và thẻ đề xuất; bấm thẻ mới hiện chi tiết. Mở phần đối chiếu thấy đúng yêu cầu, địa chỉ trích nguồn, thời điểm tra cứu, liên kết tin gốc. Tọa độ tham chiếu không xác nhận số nhà. Ở màn hình nhỏ cần thu gọn thanh bên để thao tác phần nội dung.

Tiện ích đã tải và hiển thị ghim cùng khoảng cách chim bay từ điểm tham chiếu: Đại học Y Hà Nội 895 m, Chợ Ngã Tư Sở 916 m, trung tâm thương mại Artemis 491 m; cùng mầm non, bệnh viện, phòng khám và công viên. Nguồn ngoài tải chậm trong lượt kiểm tra này.

## Bằng chứng từng tin

- **Tìm nhà tại Hà Nội** — [Chính chủ bán nhà nguyên căn gần Vin Smart City thiết kế đầy đủ công năng](https://batdongsan.com.vn/ban-nha-rieng-duong-tay-mo-14/chinh-chu-ban-nguyen-can-gan-vin-smart-city-thiet-ke-ay-u-cong-nang-pr46654044).
  Trích đoạn đối chiếu (address): Đường Tây Mỗ, Phường Tây Mỗ, Tp. Hà Nội

- **Tìm nhà tại Hà Nội** — [Bán nhà làng Văn Hóa Đông Hồ Thụy Khuê, Tây Hồ 5 tầng 1 tum, 2 phút ra Hồ Tây, giá 12,5 tỷ](https://batdongsan.com.vn/ban-nha-rieng-duong-thuy-khue-6/ban-lang-van-hoa-ong-ho-tay-ho-5-tang-1-tum-2-phut-ra-ho-tay-gia-13-5-ty-pr46572927).
  Trích đoạn đối chiếu (address): 2B/39/376 phố Thụy Khuê Tây Hồ Hà Nội

- **Tìm nhà tại Hà Nội** — [Chính chủ bán nhà Hoàng Văn Thái, 65m, 6 tầng thang máy, giá 22,5 tỷ thương lượng thoải mái ạ](https://batdongsan.com.vn/ban-nha-rieng-duong-hoang-van-thai-5/chinh-chu-ban-65m-6-tang-thang-may-gia-22-5-ti-thuong-luong-thoai-mai-a-pr46664165).
  Trích đoạn đối chiếu (address): 16 ngõ 69B/39 Hoàng Văn Thái, đường Hoàng Văn Thái, phường Phương Liệt, Hà Nội

- **Tìm nhà tại Đà Nẵng** — [Bán nhà riêng K1, đường Phan Hành Sơn, 8,5 tỷ, 110m2, đẹp, nhiều tiện ích](https://batdongsan.com.vn/ban-nha-rieng-duong-phan-hanh-son-48/ban-k1-8-5-ty-110m2-ep-nhieu-tien-ich-pr46391248).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Đà Nẵng Giá Rẻ T12/2026. 4 8,5 tỷ · 110 m² · 77,27 tr/m² · 10 · 10 · Q. Ngũ Hành Sơn (P. Ngũ Hành Sơn mới) Nhanh tay sở hữu căn nhà riêng tại K1, đường Phan Hành Sơn, phường Mỹ An, N

- **Tìm nhà tại Đà Nẵng** — [Bán homestay sát biển du lịch trọng điểm - Sơn Trà - cách bãi tắm biển chỉ 60m](https://batdongsan.com.vn/ban-nha-rieng-duong-phan-ba-phien-49/ban-homestay-sat-bien-du-lich-trong-iem-son-tra-cach-bai-tam-bien-chi-60m-pr45926964).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Đà Nẵng Giá Rẻ T12/2026. 16 12,5 tỷ · 95,3 m² · 131,16 tr/m² · 4 · 5 · Q. Sơn Trà (P. Sơn Trà mới) Bán homestay sát biển du lịch trọng điểm - Sơn Trà - cách bãi tắm biển chỉ 60m.- Di

- **Tìm nhà tại Đà Nẵng** — [Bán nhà đường Hồ Huân Nghiệp Đà Nẵng | 90m2 | Giá 12,8 tỷ thương lượng thoải mái](https://batdongsan.com.vn/ban-nha-rieng-duong-ho-huan-nghiep-1-48/ban-uong-a-nang-90m-gia-12-8-ty-thuong-luong-thoai-mai-pr46603572).
  Trích đoạn đối chiếu (title): Bán nhà đường Hồ Huân Nghiệp Đà Nẵng | 90m2 | Giá 12,8 tỷ thương lượng thoải mái

- **Tìm nhà tại tỉnh Lâm Đồng** — [Bán nhà riêng tại 20 Trần Hưng Đạo, Lộc Thắng, Bảo Lâm, 5,8 tỷ, 168 m2](https://batdongsan.com.vn/ban-nha-rieng-duong-tran-hung-dao-381/ban-tai-20-ao-loc-thang-bao-lam-5-8-ty-168-m2-pr46074217).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Lâm Đồng 3 phòng ngủ Giá Rẻ T11/2026. 4 5,8 tỷ · 168 m² · 34,52 tr/m² · 3 · 1 H. Bảo Lâm (Xã Bảo Lâm 1 mới) Đăng 1 tuần trước

- **Tìm nhà tại tỉnh Lâm Đồng** — [Bán nhà đất 220m² trung tâm Đà Lạt, đang có dòng tiền 15 triệu/tháng](https://batdongsan.com.vn/ban-nha-rieng-duong-luong-the-vinh-391/ban-lo-at-220m-trung-tam-a-lat-ang-co-dong-tien-15-trieu-thang-pr46529119).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Lâm Đồng 3 phòng ngủ Giá Rẻ T11/2026. 12 14,5 tỷ · 220 m² · 65,91 tr/m² · 3 · 3 TP. Đà Lạt (P. Xuân Hương-Đà Lạt mới) Đăng 1 tuần trước

- **Tìm nhà tại tỉnh Lâm Đồng** — [Hạ giá cần bán căn nhà mới liền kề đường Trạng Trình, P. Lâm Viên - Đà Lạt (P9)](https://batdongsan.com.vn/ban-nha-rieng-duong-trang-trinh-391/ha-gia-can-ban-can-moi-lien-ke-uong-p-lam-vien-a-lat-pr46307072).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Lâm Đồng 3 phòng ngủ Giá Rẻ T11/2026. 6 3,79 tỷ · 40 m² · 94,75 tr/m² · 3 · 3 TP. Đà Lạt (P. Lâm Viên-Đà Lạt mới) ‎Bích Liên-Oryni Đăng 1 tuần trước

- **Tìm nhà tại huyện Đức Trọng, tỉnh Lâm Đồng** — [Bán đất có nhà đẹp mặt tiền tại số 2 Nguyễn Thái Bình. 7,3 tỷ, 313 m2! Dòng tiền 5tr/th](https://batdongsan.com.vn/ban-dat-xa-duc-trong-tinh-lam-dong/ban-at-ep-mat-tien-tai-so-2-nguyen-thai-binh-10-5-ty-313-m2-hang-hiem-pr45972135).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 4 7,2 tỷ · 313 m² · 23 tr/m² X. Đức Trọng (H. Đức Trọng cũ) Đăng 26/10/2026

- **Tìm nhà tại huyện Đức Trọng, tỉnh Lâm Đồng** — [Bán nhà mặt tiền Thống Nhất, Đức Trọng](https://batdongsan.com.vn/ban-nha-mat-pho-duong-thong-nhat-xa-duc-trong-tinh-lam-dong/ban-tien-uc-trong-pr46461976).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 6 8,6 tỷ · 168 m² · 51,19 tr/m² · 3 · 2 X. Đức Trọng (H. Đức Trọng cũ) ‎Đinh Thị Lệ Giang Đăng 2 tuần trước

- **Tìm nhà tại huyện Đức Trọng, tỉnh Lâm Đồng** — [Bán nhà riêng tại Trần Hưng Đạo, 9 tỷ VND, 118 m2, 2PN, 2WC, pháp lý đầy đủ](https://batdongsan.com.vn/ban-nha-rieng-duong-tran-hung-dao-xa-duc-trong-tinh-lam-dong/ban-tai-ao-9-ty-vnd-118-m2-4pn-4wc-phap-ly-ay-u-pr46214468).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 4 9 tỷ · 118 m² · 76,27 tr/m² · 2 · 2 X. Đức Trọng (H. Đức Trọng cũ) Đăng 25/08/2026

- **Tìm nhà tại phường Phương Liệt, Hà Nội** — [Chính chủ bán nhà Hoàng Văn Thái, 65m, 6 tầng thang máy, giá 22,5 tỷ thương lượng thoải mái ạ](https://batdongsan.com.vn/ban-nha-rieng-duong-hoang-van-thai-5/chinh-chu-ban-65m-6-tang-thang-may-gia-22-5-ti-thuong-luong-thoai-mai-a-pr46664165).
  Trích đoạn đối chiếu (address): 16 ngõ 69B/39 Hoàng Văn Thái, đường Hoàng Văn Thái, phường Phương Liệt, Hà Nội

- **Tìm nhà tại phường Hòa Xuân, Đà Nẵng** — [Bán nhà đường Thanh Lương 9 Hòa Xuân đối diện công viên chỉ 7.95 tỷ - 0911 190 \*\**](https://batdongsan.com.vn/ban-nha-rieng-duong-thanh-luong-9-45/ban-uong-9-hoa-xuan-oi-dien-cong-vien-chi-8-2-ty-pr46304877).
  Trích đoạn đối chiếu (listing_text): Mua Bán nhà riêng Đà Nẵng Giá Rẻ T12/2026. 4 7,95 tỷ · 100 m² · 79,5 tr/m² · 4 · 3 Q. Cẩm Lệ (P. Hòa Xuân mới) Do gia đình có người lớn tuổi, cần chuyển đổi sang nhà có phòng ngủ dưới tầng trệt nên ch

- **Tìm nhà tại xã Đức Trọng, tỉnh Lâm Đồng** — [Bán đất có nhà đẹp mặt tiền tại số 2 Nguyễn Thái Bình. 7,3 tỷ, 313 m2! Dòng tiền 5tr/th](https://batdongsan.com.vn/ban-dat-xa-duc-trong-tinh-lam-dong/ban-at-ep-mat-tien-tai-so-2-nguyen-thai-binh-10-5-ty-313-m2-hang-hiem-pr45972135).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 4 7,2 tỷ · 313 m² · 23 tr/m² X. Đức Trọng (H. Đức Trọng cũ) Đăng 26/10/2026

- **Tìm nhà tại xã Đức Trọng, tỉnh Lâm Đồng** — [Bán nhà mặt tiền Thống Nhất, Đức Trọng](https://batdongsan.com.vn/ban-nha-mat-pho-duong-thong-nhat-xa-duc-trong-tinh-lam-dong/ban-tien-uc-trong-pr46461976).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 6 8,6 tỷ · 168 m² · 51,19 tr/m² · 3 · 2 X. Đức Trọng (H. Đức Trọng cũ) ‎Đinh Thị Lệ Giang Đăng 2 tuần trước

- **Tìm nhà tại xã Đức Trọng, tỉnh Lâm Đồng** — [Bán nhà riêng tại Trần Hưng Đạo, 9 tỷ VND, 118 m2, 2PN, 2WC, pháp lý đầy đủ](https://batdongsan.com.vn/ban-nha-rieng-duong-tran-hung-dao-xa-duc-trong-tinh-lam-dong/ban-tai-ao-9-ty-vnd-118-m2-4pn-4wc-phap-ly-ay-u-pr46214468).
  Trích đoạn đối chiếu (listing_text): Mua bán nhà đất tại Xã Đức Trọng, Lâm Đồng, giá 7 - 10 tỷ. 4 9 tỷ · 118 m² · 76,27 tr/m² · 2 · 2 X. Đức Trọng (H. Đức Trọng cũ) Đăng 25/08/2026

## Giới hạn

Không thể bảo đảm mọi địa bàn luôn có tin bán phù hợp. Kết quả rỗng được ghi là chưa truy xuất được tin đủ chứng cứ, không kết luận không có nhà bán. Đối chiếu dựa trên nội dung tin/thẻ tin/danh mục do nguồn cung cấp, không phải kiểm chứng thực địa hoặc xác nhận ranh giới hành chính chính thức. Không tự suy diễn tên địa bàn sau thay đổi hành chính. Có URL nguồn không đồng nghĩa nguồn đã được sale xác minh.

Ảnh, pháp lý và giá vẫn cần kiểm tra từ tin gốc; các ghim theo đường chỉ là tham chiếu gần đúng. Các ca ngân sách/phòng ngủ rỗng không được thay bằng tin đắt hơn hoặc ở địa bàn khác.

Dữ liệu đầy đủ: [bản ghi và kiểm tra](location-audit-2026-12-14.json), [lượt đầu](location-live-initial-2026-12-14.json), [lượt sau sửa](location-live-verified-2026-12-14.json), [thử lại](location-live-recheck-2026-12-14.json).
