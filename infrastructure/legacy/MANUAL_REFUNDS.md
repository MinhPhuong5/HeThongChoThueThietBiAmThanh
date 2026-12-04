# Hoàn tiền thủ công — Echo Rent

Áp dụng theo yêu cầu ngày 02/12/2026. Khách thanh toán online theo luồng hiện có; khoản hoàn mới được ADMIN chuyển trong ứng dụng ngân hàng. Echo Rent không chuyển tiền, không gọi VNPAY Refund API, không nhận mật khẩu ngân hàng. Trạng thái “Hoàn tất” là xác nhận và bằng chứng do ADMIN ghi nhận, không phải xác minh của ngân hàng qua API.

## Quyền lợi và số tiền

Backend xác định khoản hoàn từ giao dịch thực tế đã xác minh. Hủy trước bàn giao hoàn toàn bộ khoản thuộc nghĩa vụ, gồm gia hạn đã trả; hủy sau bàn giao và trả sớm không hoàn. Thu thừa và bù trừ Saga tạo nghĩa vụ riêng, mỗi giao dịch thu chỉ có một nghĩa vụ. Không cho người dùng nhập số tiền hoàn.

Rental ghi nghĩa vụ bền vững rồi giải phóng thiết bị và kết thúc hủy. Đơn CANCELLED, reservation RELEASED, payment gốc PAID; khoản hoàn theo dõi độc lập. Khoản hệ thống nợ khách không trở thành công nợ khách và không chặn đặt đơn mới.

## Hướng dẫn CUSTOMER

1. Mở **Hoàn tiền**, chọn khoản của mình.
2. Nhập ngân hàng, số tài khoản và tên chủ tài khoản chính xác. Khi chưa có ADMIN tiếp nhận có thể cập nhật lại.
3. Sau tiếp nhận, tài khoản được đóng băng. Nếu nhập sai, liên hệ ADMIN để kiểm tra giao dịch trước khi mở lại.
4. Theo dõi trạng thái và lịch sử. Sau lưu chỉ hiện số tài khoản che một phần; bằng chứng ngân hàng và ghi chú nội bộ dành cho ADMIN.

Không lưu thông tin ngân hàng, dữ liệu nhập xác nhận hay file bằng chứng trong localStorage/sessionStorage. Các kho này chỉ giữ JWT trong phiên và ID thao tác/bộ lọc theo tài khoản. File cần chọn lại sau reload; trước gửi lại phải kiểm tra thao tác cũ đã thành công hay chưa.

## Hướng dẫn ADMIN

1. Lọc **Hoàn tiền** theo trạng thái, khách, đơn hoặc thời gian; kiểm tra nghĩa vụ và payment gốc.
2. **Tiếp nhận** để nhận quyền xử lý. Hai ADMIN đồng thời chỉ một người thành công. Kiểm tra tài khoản đã chốt, số tiền và nội dung.
3. Có thể dùng QR hoặc sao chép thông tin để nhập thủ công. Trong ứng dụng ngân hàng phải tự đối chiếu tên người nhận, tài khoản, ngân hàng, số tiền và nội dung trước chuyển.
4. Sau khi ứng dụng ngân hàng xác nhận thành công, upload ảnh bằng chứng, chọn ngân hàng gửi, nhập mã giao dịch, thời điểm chuyển và ghi chú. Kiểm tra màn hình xác nhận cuối rồi xác nhận đã đối chiếu trong ứng dụng ngân hàng.
5. Nếu mất phản hồi: kiểm tra trạng thái/ID thao tác trước. **Không chuyển tiền lại vì trang báo timeout.** Thao tác xác nhận lặp cùng ID không ghi thêm giao dịch.
6. Nếu giao dịch chưa rõ kết quả, chuyển **Cần xác minh**. Chỉ mở lại khi đã kiểm tra lịch sử ngân hàng và xác nhận chưa chuyển; phải có lý do. Mở lại xóa quyền tiếp nhận để ADMIN khác có thể nhận, đồng thời giữ lịch sử tài khoản trước đó. Không tự mở lại theo thời gian.
7. Khi hoàn tất, dữ liệu tiền, người nhận, mã giao dịch và thời gian bất biến. ADMIN đã xác nhận có thể bổ sung ảnh với lý do ít nhất 10 ký tự, tạo mục audit mới; không sửa/xóa bằng chứng hay giao dịch gốc.

Hệ thống chống xác nhận trùng theo khoản hoàn/ID thao tác và ngân hàng gửi + mã giao dịch + ngày Việt Nam. Nó không thể ngăn ADMIN tự chuyển hai lần ngoài ứng dụng, hoặc kiểm chứng mã ngân hàng nhập có thật; bước đối chiếu ngân hàng là trách nhiệm người chuyển.

## Trạng thái và dữ liệu lịch sử

`AWAITING_BANK_INFO → PENDING → PROCESSING → COMPLETED`; `PROCESSING → NEEDS_REVIEW`; sau xác minh chưa chuyển có thể mở lại về PENDING/AWAITING_BANK_INFO. PROCESSING không bị worker tự đổi thành thất bại/hoàn tất.

Refund gateway cũ giữ phương thức GATEWAY_VNPAY và snapshot tham chiếu, amount, transaction, detail, trạng thái cũ. PENDING/UNKNOWN/PROCESSING cũ chuyển NEEDS_REVIEW và bị chặn chuyển khoản thủ công; REFUNDED cũ giữ nguyên. Cần đối chiếu riêng dữ liệu legacy trước khi quyết định nghiệp vụ tiếp theo. Không có thao tác tự chuyển legacy thành khoản có thể trả lại ngay.

## QR và bằng chứng

QR sinh cục bộ từ snapshot đã chốt, số tiền backend, nội dung `ECHORENT RF...`. Danh mục BIN công khai được đóng gói từ [VietQR banks](https://api.vietqr.io/v2/banks); cấu trúc TLV/CRC tham khảo [mã nguồn VietQR](https://github.com/subiz/vietqr/blob/master/vietqr.go). Không gửi số tài khoản hoặc thông tin khách đến dịch vụ QR bên ngoài. Ngân hàng/độ dài tài khoản không hỗ trợ QR vẫn giữ đầy đủ thông tin nhập thủ công. QR được tạo không đồng nghĩa giao dịch đã chuyển hoặc mọi ứng dụng ngân hàng đều đã được nghiệm thu quét thật.

Ảnh JPEG/PNG/WebP tối đa 5 MB, kiểm tra nội dung thực và giới hạn pixel, tái mã hóa, hash chống trùng. Volume `payment-refund-evidence` riêng; tải ảnh qua API ADMIN có JWT, no-store; không có URL public. Bằng chứng sau hoàn tất chỉ bổ sung, không ghi đè. Snapshot backup gồm cả volume và metadata Payment.

## Giám sát và phục hồi

ADMIN/System theo dõi số khoản chờ, chờ ngân hàng, đang xử lý, cần xác minh và tổng tiền chưa hoàn. Ngưỡng cấu hình: ALERT_REFUND_PROCESSING_HOURS=24, ALERT_REFUND_WAITING_HOURS=48, ALERT_REFUND_DELIVERY_SECONDS=300; chỉ cảnh báo, không chuyển tiền/đổi trạng thái tài chính. Worker Payment có heartbeat và outbox retry từng event; projection Rental dùng revision để chống event cũ ghi đè.

Schema hiện tại: Rental 0004, Equipment 0007, Payment 0002. Không downgrade Payment 0002; không chạy code hoàn tự động trên schema này. Rollback chỉ sang image được xác minh tương thích manual-refund. Sự cố schema cần migration tiến hoặc restore vào project riêng để kiểm chứng trước, không restore đè DB đang dùng.

## Demo bằng môi trường test

Chạy `test_stack.py up`, `tests/manual_refund_host.py` và Playwright `manual-refunds.spec.ts` bằng Python trong venv. Fixture TESTONLY ký callback hiện có, tạo paid cancellation, thông tin ngân hàng giả và bằng chứng giả; kiểm thử ADMIN/CUSTOMER, QR, restart, mất phản hồi, hết phiên và chống trùng. Fixture không được import hoặc cung cấp endpoint trong app production. Không có giao dịch ngân hàng thật trong demo này.
