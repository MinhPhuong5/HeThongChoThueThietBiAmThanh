# Kiến trúc SOA

Ba business service độc lập, mỗi service chạy FastAPI và sở hữu một PostgreSQL riêng, một tài khoản DB riêng. Không có FK hay truy vấn nghiệp vụ xuyên database. `services/common` chỉ chứa mã được đóng gói vào từng image; không phải service thứ tư.

```mermaid
flowchart LR
    UI[React / Vite] --> N[Nginx]
    N --> R[Rental: auth, orders, debts, receipts, Saga]
    N --> E[Equipment: catalogue and physical stock]
    N --> P[Payment: VNPAY and refunds]
    R -->|authenticated REST| E
    R -->|authenticated REST| P
    P -->|durable payment event / REST| R
    R --> RD[(rental_db)]
    E --> ED[(equipment_db)]
    P --> PD[(payment_db)]
    P <-->|HMAC SHA512| V[VNPAY Sandbox]
```

JWT RS256 do Rental ký; Equipment và Payment chỉ được mount public key. Claims bắt buộc gồm sub, role, iat, exp, issuer và audience. Vai trò đăng ký luôn CUSTOMER. Tạo ADMIN bằng CLI cục bộ; không có API nâng quyền. Nginx giới hạn tốc độ đăng nhập/đăng ký và chặn toàn bộ đường dẫn `/internal/`. Các API nội bộ vẫn xác thực token service khi gọi trực tiếp trong mạng Docker.

## Ranh giới dữ liệu và khóa

- Rental khóa dòng đơn và trạng thái chuyển tiếp để ngăn bàn giao/hủy/trả đồng thời; công nợ khóa theo tài khoản khi tạo đơn và thanh toán gộp.
- Equipment khóa loại và các unit trong transaction, phân bổ theo mã chuẩn hóa tăng dần. PostgreSQL `btree_gist` và exclusion constraint trên `tstzrange(start_at,end_at,'[)')` bảo vệ cuối cùng chống trùng lịch. Thiếu một loại sẽ rollback toàn bộ transaction.
- Thiết bị được khách giữ có `custody_order`; lịch hết hạn không tự biến thành đã trả. Hỏng/mất vẫn giữ lịch thuê tương lai để admin phát hiện và thay thế trước bàn giao; không âm thầm cấp thiết bị hỏng.
- Payment khóa payment khi nhận IPN và unique gateway transaction ID để chống lặp. Giao dịch thu thêm khác ID tạo nghĩa vụ hoàn phần dư.

## Orchestration và outbox

`saga_operations` và `outbox_events` được ghi cùng transaction với thay đổi đơn. Worker dispatch outbox vào hàng đợi Saga trong DB và quét các Saga pending. Mỗi bước gọi Equipment/Payment có operation ID ổn định và trạng thái được lưu. Không giữ transaction DB trong lúc gọi HTTP. Session-level advisory lock được commit trước HTTP; lock tự giải phóng khi tiến trình chết. Khóa theo operation và order ngăn nhiều worker xử lý trùng.

Network timeout chỉ tạo retry với backoff tối đa 120 giây. Equipment/Payment ghi kết quả theo ID và fingerprint, nên retry có thể truy vấn lại kết quả cũ. Những lỗi xác định 4xx chuyển FAILED; giữ chỗ chưa xác nhận sẽ tự hết hạn. Hủy ghi nghĩa vụ hoàn tiền trước khi giải phóng lịch; thanh toán đến muộn sau hủy/hết hold tạo refund và không tự cấp thiết bị khác.

Payment ghi event cùng transaction với giao dịch đã xác minh, giao lại qua REST đến Rental cho tới khi được nhận. Rental ghi nhận event idempotent và kiểm tra lại payment qua API nội bộ trước khi xác nhận đơn/chứng từ. Browser redirect chỉ hiển thị trạng thái đang chờ.

Outbox Payment lấy tối đa 30 event đến hạn mỗi lượt: ưu tiên tối đa 20 event chưa từng gửi gần nhất, phần còn lại lấy công việc đến hạn cũ nhất (bao gồm retry). Khi ít event mới, backlog được dùng hết phần trống. Cách chia lượt giữ tiến độ cho cả hai nhóm, tránh hàng trăm giao lại lỗi cũ che event mới; lỗi vẫn backoff riêng, không tự kết luận thất bại giao dịch. Projection hoàn tiền có revision chống event cũ ghi đè trạng thái mới. Không thay đổi số worker tài chính hoặc gọi API hoàn gateway.

## Chứng từ và bằng chứng

Receipt là snapshot JSONB, có trigger PostgreSQL từ chối UPDATE/DELETE. PDF chỉ đọc snapshot, dùng font Unicode trong image Rental và không ghi lại dữ liệu chứng từ. Các biên bản nghiệp vụ được hợp nhất vào `workflow_records` với kind HANDOVER, RETURN, REPLACEMENT, SCHEDULE_ADJUSTMENT; snapshot bồi thường nằm ở `financial_obligations.detail`. Cách hợp nhất giảm bảng lặp cấu trúc nhưng vẫn giữ actor, timestamp, thiết bị, bằng chứng và lịch sử bất biến qua API.

Ảnh được kiểm tra nội dung thực bằng Pillow, tối đa 5 MB, lưu private volume; URL tải ảnh luôn kiểm tra quyền sở hữu đơn hoặc ADMIN. Hash nội dung ngăn tải lại cùng ảnh để đáp ứng giả điều kiện hai ảnh. UUID và mã vật lý chỉ đi vào DTO ADMIN; DTO CUSTOMER, operation status, catalogue và receipt không chứa allocation vật lý.

## Giới hạn cần nghiệm thu

Chưa nghiệm thu thanh toán Sandbox thật; phần này tạm hoãn. Hoàn tiền mới dùng MANUAL_BANK_TRANSFER: Payment lưu nghĩa vụ, tài khoản chốt, quyền ADMIN, bằng chứng private và audit; ADMIN tự chuyển bằng ứng dụng ngân hàng. Không có lệnh Refund API hoặc retry hoàn gateway. Refund gateway cũ chưa rõ kết quả bị đóng băng NEEDS_REVIEW, giữ snapshot gốc. Xác nhận ADMIN không phải xác minh chuyển khoản qua API. Xem docs/MANUAL_REFUNDS.md. TLS local có smoke test; Internet chưa nghiệm thu.

## Danh mục và cổng service

Equipment tiếp tục sở hữu duy nhất equipment_db, gồm ba cấp Category → Product (EquipmentType) → PhysicalUnit. Quản lý danh mục nằm trong Equipment, không có business service mới. Mỗi thao tác giữ chỗ mới kiểm tra category ACTIVE với shared row lock, phối hợp với exclusive row lock của việc đổi trạng thái để tránh bỏ qua kiểm tra khi admin ngừng danh mục đồng thời. Các thao tác trên cam kết đã có giữ nguyên luồng Saga và không kiểm tra lại category ACTIVE.

Nginx nghe 80, Vite development 5173, Rental 8001, Equipment 8002, Payment 8003; PostgreSQL 5432. Docker chỉ publish Gateway. `.env.example` dùng host 80; máy hiện tại override host 8001 vì cổng 80 đang bị chiếm. Frontend chỉ dùng URL tương đối qua Gateway, kể cả các route danh mục mới.

## Phục hồi và vận hành

Ý định frontend lưu ID/payload gốc theo tài khoản; backend giữ PK/fingerprint và khóa advisory khi tiếp nhận. HTTP 401 tập trung chỉ xử lý token đã gửi còn là token hiện tại, nên 401 đến muộn không xóa phiên mới. 403/5xx/network không đăng xuất. Bản nháp không là dữ liệu nghiệp vụ chính.

Equipment phát hành báo giá batch có HMAC nội bộ, có hạn và gắn giỏ/lịch/rate; Rental kiểm chứng trước tạo đơn và Equipment kiểm tra rate dưới khóa khi giữ chỗ. Không thêm business service/database. Thời gian chọn được chuyển theo +07:00, lưu UTC/timestamptz.

Log JSON/correlation và metrics là module đóng gói trong từng service, không phải business service thứ tư. Rental tổng hợp metrics qua REST, chỉ ADMIN truy cập. Backup giữ DB + ảnh trong cửa sổ dừng writer; restore vào môi trường mới bị chặn egress. Xem docs/operations.md cho giới hạn và quy trình.

Giỏ được giữ khi BOOKING đang chờ hoặc thất bại; chỉ xóa sau khi server xác nhận hoàn tất và payload khớp đúng giỏ/lịch. Mất response rồi mở lại vẫn dùng operation ID/payload cũ; token báo giá mới không tạo một ý định đặt thuê mới. Khi bàn giao đã hoàn tất, thao tác trả được phép tiếp tục; bước còn chưa rõ kết quả vẫn ngăn thay đổi ý định. Yêu cầu POST được chặn nếu phiên đã đổi trong lúc chờ tra cứu, và phản hồi cũ không được ghi đè trạng thái kết thúc/acknowledgment mới hơn.
