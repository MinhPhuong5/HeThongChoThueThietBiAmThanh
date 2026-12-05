# Database và migration

| Service | DB | Head | Dữ liệu sở hữu |
|---|---|---|---|
| Rental | rental_db | 0006 | users, orders/items, workflow_records, compensation_evidence, saga_operations, outbox_events |
| Equipment | equipment_db | 0008 | categories, types, units, allocation_groups, reservations, condition_history, operations, product_images |
| Revenue | revenue_db | rev0002 | revenue_events, revenue_entries |

Không thay đổi migration đã phát hành. Rental 0005 gắn workflow_version=LEGACY cho dữ liệu đã có, mặc định OFFLINE_V1 cho dữ liệu mới; worker chỉ chạy OFFLINE_V1. Migration từ chối đơn hoặc Saga cũ chưa kết thúc. Thêm snapshot danh mục/tiền thuê theo sản phẩm, thời điểm bàn giao/trả và phí chính thức. Tables financial_obligations/rental_extensions được khóa ghi bởi trigger; receipts cũ bất biến. Không import sang Revenue.

Equipment 0008 cho phép expires_at null ở reservation group đã xác nhận; không có expiration worker. Lịch active được giữ đến release/return. Exclusion constraint chống giao nhau [start,end), khóa type/unit khi phân bổ, custody guard chặn giao unit chưa trả.

Revenue có unique source, unique(order_id,stage), unique(source_id,kind,product_id), fingerprint và trigger cấm sửa/xóa facts. Số tiền BIGINT, tính và phân bổ bằng số nguyên/Decimal. Product/category snapshot được lưu ở Rental lúc đặt và Revenue lúc nghiệp vụ hoàn tất.

Chuyển đổi Payment cũ: backup xác thực trước khi đóng writers; kiểm tra trạng thái cũ; chuyển tất cả bảng sang legacy_payment (kể cả alembic_version cũ), trigger cấm INSERT/UPDATE/DELETE/TRUNCATE; đổi DB thành revenue_db, ngừng role payment đăng nhập. Không xóa volume/ảnh, không tự xác nhận hay hủy nghĩa vụ cũ. Role doanh thu dùng DB riêng; schema cũ không được application truy cập trong luồng mới.

Tên volume vật lý payment-db được giữ có chủ đích để không mất cluster cũ. Compose chỉ có rental-db/equipment-db/revenue-db. Backup dump cả schema legacy và đếm từng bảng; restore kiểm số dòng, revision và hash tất cả file. Chỉ restore sang project echo-restore-* mới; không downgrade database hay chạy mã Payment trên Revenue.

Rental 0006 thêm delivery_address và shipping_fee (đơn cũ giữ null/0). Revenue rev0002 thêm địa chỉ vào source event/entry, phí giao hàng vào source event và kind SHIPPING. Giữ trigger bất biến; quantity của SHIPPING bằng 0. Tổng order.total gồm tiền thuê và phí ship một lần; Revenue rental_revenue vẫn là RENTAL + OVERDUE, total thêm COMPENSATION + SHIPPING.
