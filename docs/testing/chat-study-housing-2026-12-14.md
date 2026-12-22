# Kiểm thử bổ sung chat, thi CCMG và tìm nhà — 14/12/2026

Ứng dụng: http://127.0.0.1:8841/ui/#chat. Thao tác trên trình duyệt đang mở, sử dụng API và dữ liệu local thực tế.

## Kết quả kiểm tra trực tiếp

| Case | Kết quả | Bằng chứng |
| --- | --- | --- |
| Chat chào hỏi / giới thiệu chức năng | Chưa đạt | POST /api/v1/chat với “Xin chào, bạn có thể giúp gì?” không trả nội dung trong 30,03 giây. Không đánh dấu thành công khi chỉ hiện thông báo lỗi. |
| Chat hết thời hạn chờ | Đạt sau sửa | Sau 30 giây hiện thông báo thử lại; không còn dấu chờ vô hạn. |
| Mở ôn thi CCMG 10 câu | Đạt | Câu hỏi và 4 phương án xuất hiện từ ngân hàng thật. |
| Chọn đáp án và chấm sai | Đạt về thao tác | Chấm sau khi chọn; khóa các nút đã trả lời, hiện giải thích và câu kế tiếp. |
| Chấm đúng | Đạt về thao tác | Trong phiên kiểm tra có 1 đáp án đúng, phản hồi “Chính xác”. |
| Hoàn thành bộ 10 câu | Đạt về luồng và thống kê | Hoàn thành 10/10, đúng 1, độ chính xác 10%; điểm phù hợp với 10 lần chọn thử. |
| Mở đề thi thử 50 câu | Đạt bước khởi tạo | Hiện “Bắt đầu thi thử 50 câu” và câu đầu. Chưa làm hết 50 câu trên UI. |
| Gõ “Dừng thi” | Đạt | Thoát chế độ ôn thi, hiện các lựa chọn tiếp tục. |
| Chuyển trực tiếp từ đang thi sang tìm nhà | Đạt sau sửa | Câu hỏi cũ bị khóa; tìm nhà không còn giữ phiên thi để hiểu nhầm lượt nhập ngân sách kế tiếp. |
| Tìm nhà Hà Nội | Đạt | Hiện 3 tin, 3 ảnh bìa tải được. |
| Hỏi “Căn nào có giá thấp nhất?” | Đạt sau sửa | Trả căn giá 6,7 tỷ từ danh sách đang có, vẫn giữ 3 thẻ; không chạy tìm kiếm mới. |
| Bổ sung “dưới 7 tỷ” | Đạt sau sửa | Còn 1 tin giá 6,7 tỷ; giữ điều kiện dưới thay vì đổi thành ngân sách khoảng với dung sai. |
| Chuyển “nhà ở Hoàn Kiếm Hà Nội” | Đạt | Hiện 1 tin giá 1,36 tỷ, ảnh tải được, vẫn giữ ngân sách đã nhập. |

## Các lỗi mã nguồn đã sửa trong đợt này

- Nhận diện đúng câu gợi ý “giá thấp nhất” để so sánh danh sách sẵn có.
- Giữ toán tử “dưới”, “tối đa”, “không quá” khi xây dựng truy vấn từ hội thoại.
- Hủy request chat đang chờ khi chuyển tác vụ/reset; thêm thời hạn 30 giây và bỏ loading cũ.
- Hiển thị xuống dòng thực giữa các tin nhắn backend thay vì chuỗi ký tự \n.
- Khóa đáp án của phiên thi cũ khi có lượt hội thoại mới; rời phiên thi khi người dùng yêu cầu tìm nhà.
- Không ghi đè gợi ý của lượt mới bằng phản hồi đã hủy.

## Vấn đề còn tồn tại

1. **Chat tổng quát chưa phản hồi trong 30 giây.** Kiểm tra API thực và UI đều xác nhận. Thời hạn chờ chỉ giúp UI không treo, chưa khắc phục dịch vụ sinh câu trả lời phía sau.
2. **Dữ liệu câu CD10_81 không thống nhất:** đáp án đang chấm là C (“Buộc giải thể tổ chức”), trong khi phần giải thích/trích dẫn đi kèm nêu nội dung tương ứng phương án A (“Tước quyền sử dụng giấy phép/chứng chỉ hành nghề hoặc đình chỉ hoạt động”). Đây là đối chiếu nội bộ giữa đáp án và giải thích hiển thị, không phải kết luận thẩm định pháp lý. Không tự sửa đáp án trong nguồn hoặc database. Cần rà soát bản dữ liệu đã duyệt trước khi dùng kết quả thi để đánh giá người học.

## Kiểm thử tự động

```powershell
.\venv\Scripts\python.exe -m pytest tests/api/test_learning_routes.py tests/api/test_listing_search_routes.py tests/unit/housing -q
node --test tests/frontend/*.test.cjs
node --check frontend/app.js
```

Kết quả: **106 kiểm thử Python/API và 12 kiểm thử frontend qua**. Có một cảnh báo deprecation từ FastAPI/Starlette TestClient, không làm thất bại kiểm thử. Test tự động dùng dữ liệu kiểm soát; không chứng minh chat LLM trực tiếp đang hoạt động và không xác thực nội dung pháp lý của ngân hàng câu hỏi.

Trình duyệt không ghi nhận lỗi JavaScript ở các lượt kiểm tra cuối. Tin nhà lấy từ nguồn công khai có thể thay đổi; chỉ những tin có tọa độ đủ chính xác mới được ghim.
