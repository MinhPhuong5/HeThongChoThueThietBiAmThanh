# Kịch bản demo

1. Khởi động bằng README, dùng catalogue hiện có. Chỉ seed khi khởi tạo mới được chủ động yêu cầu; không reseed dữ liệu đang dùng. Đăng ký CUSTOMER trên giao diện.
2. Chọn loại và số lượng, đặt ngày nhận/trả 08:00–21:30 theo mốc 30 phút, đặt trước 60 phút. Kiểm tra giỏ và tạo đơn. Equipment phân bổ theo mã tăng dần, không cho khách chọn mã.
3. Nếu đã cấu hình VNPAY thật, mở URL thanh toán và thực hiện giao dịch Sandbox. Chờ IPN qua HTTPS công khai. Refresh đơn tới CONFIRMED; không xem redirect là đã thanh toán.
4. ADMIN xem đơn và mã vật lý; đến giờ nhận, kiểm tra đủ mã, xác nhận bàn giao. Có thể chọn thiết bị thay cùng loại hoặc điều chỉnh hạn trả ngay trong bước này; xung đột lịch sẽ bị từ chối.
5. CUSTOMER yêu cầu gia hạn trước hạn, thanh toán trong hold 10 phút; hạn cũ giữ nguyên khi thanh toán chưa xác minh hoặc hold hết hạn.
6. ADMIN trả toàn bộ, ghi tình trạng từng thiết bị. Hỏng/mất cần ghi chú và hai ảnh khác nhau. Hệ thống tính phí quá hạn với hai giờ miễn phí, tạo công nợ snapshot.
7. CUSTOMER thấy công nợ, thanh toán gộp bằng VNPAY, tải chứng từ PDF. Đơn mới bị chặn cho đến khi công nợ được thanh toán.
8. Với đơn khác trước bàn giao, hủy và kiểm tra CANCELLED/RELEASED, payment gốc PAID và refund AWAITING_BANK_INFO. CUSTOMER bổ sung ngân hàng; ADMIN tiếp nhận, xem QR, tự đối chiếu/chuyển khoản, upload bằng chứng và xác nhận COMPLETED. Khi chưa rõ kết quả giữ NEEDS_REVIEW, không tự chuyển lại. Demo test dùng dữ liệu giả, không chuyển tiền thật; xem docs/MANUAL_REFUNDS.md.

## Demo tự động khi chưa có credentials VNPAY

`test_stack.py sagas` chạy database/service thật trong Docker project riêng và gửi IPN do bài kiểm thử ký bằng test secret riêng; không mở/thu tiền từ VNPAY. `test_stack.py recovery` thực sự dừng Equipment, restart Rental giữa Saga, gửi IPN mô phỏng khi Rental tắt và kiểm chứng phục hồi, sau đó kiểm chứng thanh toán đến sau hold expiry tạo refund pending. Những kịch bản này không thay thế nghiệm thu Sandbox thật.

Không có endpoint thanh toán giả lập hay “đánh dấu đã trả tiền” trong ứng dụng. Các script điều khiển thời gian và trạng thái nằm ở tests/, chỉ mount vào test project và không được đóng gói vào business service image.
