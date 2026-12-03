# Database và migration

| Service | Database | Bảng |
|---|---|---|
| Rental | rental_db | users, rental_orders, rental_items, rental_extensions, financial_obligations, receipts, workflow_records, compensation_evidence, saga_operations, outbox_events |
| Equipment | equipment_db | equipment_categories, equipment_types, equipment_units, allocation_groups, reservations, equipment_condition_history, equipment_operations |
| Payment | payment_db | payments, gateway_transactions, gateway_events, refunds, refund_operations, refund_history, refund_evidence |

Các bảng lặp cấu trúc từ đề bài được hợp nhất: biên bản trả/bàn giao/thay thế/điều chỉnh dùng workflow_records.kind; hồ sơ bồi thường và snapshot từng khoản dùng financial_obligations + compensation_evidence; payment attempt và batch được đại diện bằng payment reference/kind và Saga DEBT + obligation.batch_id. Không có FK xuyên DB. Các quyết định này được ghi rõ để đối chiếu với đề bài, không xem tên bảng là bằng chứng đã kiểm thử.

Tất cả tiền VND dùng BIGINT và integer; tính trung gian bằng Decimal. Thời gian dùng timestamptz, API bắt buộc timezone, policy Việt Nam. Reservation dùng khoảng nửa mở `[start_at,end_at)`.

Migration 0001 của từng service dùng SQL snapshot cố định trong alembic/schema_0001.sql. Equipment 0002 mở rộng ID group theo operation ID. Rental 0002 thêm hash bằng chứng và trigger bất biến chứng từ. Khi đổi model phải tạo migration mới; không chạy lại exporter ghi đè baseline. Không tự downgrade hoặc xóa volume. Local startup dùng common.migrate với advisory lock của database sở hữu. Production chạy migration tuần tự bằng release.py trước khi bật app, không chạy migration trong từng replica.

Ràng buộc: unique email/code/type name, unique order/type item, positive money/quantity, end > start, FK nội bộ, unique gateway transaction/payment reference/receipt payment, unique evidence content theo order/unit, exclusion active unit interval. Các nghiệp vụ trạng thái và quyền được validate ở API dưới row lock.

Backup dừng toàn bộ ingress/writer/worker rồi lấy cả ba pg_dump và kho ảnh trong cùng thời gian đóng băng ghi; ba dump đang ghi đồng thời không được coi là snapshot nhất quán. Dùng infrastructure/scripts/backup/snapshots.py và xem docs/operations.md. Khôi phục phải giữ nguyên ID và JWT keys nếu cần giữ phiên đang hoạt động. Không dùng `docker compose down -v` trên dữ liệu cần giữ.

## Danh mục sản phẩm — migration 0004

`equipment_categories` sở hữu id UUID, code UNIQUE, name, description, status (CHECK ACTIVE/INACTIVE), created_at, updated_at. `equipment_types.category_id` NOT NULL có index và FK ON DELETE RESTRICT; brand và specifications JSONB ở cấp sản phẩm. Danh mục không sở hữu giá. Migration đọc 8 bản ghi mặc định từ data JSON, chuyển tên cũ sang FK và giữ tên tùy chỉnh cũ thành bản ghi LEGACY_* trước khi bỏ cột chữ category. Không xóa sản phẩm, unit, reservation, group hoặc dữ liệu ở database khác. API không hỗ trợ xóa danh mục.

Trước/sau migration trên dữ liệu hiện có đã so sánh hash của các cột nghiệp vụ cũ: 16 sản phẩm, 32 unit, 13 group, 15 reservation giữ nguyên (83.md và 86.md). Seed thêm bộ 35/96; đây không phải số tổng toàn DB sau khi giữ dữ liệu cũ. Alembic check cả ba service không phát hiện drift (91.md).

## Migration vận hành

Rental 0003 thêm trạng thái tài khoản chỉ đọc, timestamps/lịch sử bước Saga và index danh sách. Equipment 0005 thêm index phân trang. Đều là migration tiến, không sửa dữ liệu seed. Chỉ xét trạng thái ACTIVE/INACTIVE cho hiển thị; không có thao tác khóa/xóa/đổi mật khẩu khách hàng mới.

Các API danh sách trả items/page/page_size/total/total_pages, page_size tối đa 100, ID làm tiêu chí phụ. Aggregate khách hàng và dữ liệu đơn theo trang dùng truy vấn nhóm/batch. Lịch sử đầy đủ có endpoint phân trang riêng. Các số tổng công nợ lấy từ backend trên toàn phạm vi tài khoản, không tính bằng tổng của trang đang xem.

## Migration 02/12/2026

Rental 0004: refund_revision ngăn projection outbox đến trễ ghi đè trạng thái mới. Equipment 0006/0007: product_images, registry thao tác và unique(type_id,content_hash), giữ nguyên URL ảnh cũ và metadata sản phẩm. Payment 0002: mở rộng refunds hiện có; thêm refund_operations, refund_history, refund_evidence trong payment_db; không FK xuyên service. Quan hệ Payment → Transaction → Refund → History/Evidence/Operation. Refund.business_key duy nhất theo transaction; bank transfer duy nhất theo sender BIN + reference + ngày Việt Nam. Trigger chặn xóa nghĩa vụ, sửa tài chính hoàn tất và UPDATE/DELETE audit/evidence.

Migration giữ amount, payment/transaction IDs, gateway_request_id, detail và timestamp legacy; snapshot trạng thái gốc, chuyển pending/unknown/processing gateway cũ thành NEEDS_REVIEW và cấm hoàn thủ công ngay. REFUNDED cũ giữ nguyên. Downgrade Payment bị từ chối, không có thao tác chuyển legacy chưa rõ sang khoản mới tự động. Volume private payment-refund-evidence chứa file, DB giữ hash/actor/filename; backup phải đối chiếu cả hai.
