# Database và migration

| Service | Database | Bảng |
|---|---|---|
| Rental | rental_db | users, rental_orders, rental_items, rental_extensions, financial_obligations, receipts, workflow_records, compensation_evidence, saga_operations, outbox_events |
| Equipment | equipment_db | equipment_types, equipment_units, allocation_groups, reservations, equipment_condition_history, equipment_operations |
| Payment | payment_db | payments, gateway_transactions, gateway_events, refunds |

Các bảng lặp cấu trúc từ đề bài được hợp nhất: biên bản trả/bàn giao/thay thế/điều chỉnh dùng workflow_records.kind; hồ sơ bồi thường và snapshot từng khoản dùng financial_obligations + compensation_evidence; payment attempt và batch được đại diện bằng payment reference/kind và Saga DEBT + obligation.batch_id. Không có FK xuyên DB. Các quyết định này được ghi rõ để đối chiếu với đề bài, không xem tên bảng là bằng chứng đã kiểm thử.

Tất cả tiền VND dùng BIGINT và integer; tính trung gian bằng Decimal. Thời gian dùng timestamptz, API bắt buộc timezone, policy Việt Nam. Reservation dùng khoảng nửa mở `[start_at,end_at)`.

Migration 0001 của từng service dùng SQL snapshot cố định trong alembic/schema_0001.sql. Equipment 0002 mở rộng ID group theo operation ID. Rental 0002 thêm hash bằng chứng và trigger bất biến chứng từ. Khi đổi model phải tạo migration mới; không chạy lại exporter ghi đè baseline. Không tự downgrade hoặc xóa volume. Startup tự `alembic upgrade head`; chỉ chạy một replica migration khi triển khai nhiều replica.

Ràng buộc: unique email/code/type name, unique order/type item, positive money/quantity, end > start, FK nội bộ, unique gateway transaction/payment reference/receipt payment, unique evidence content theo order/unit, exclusion active unit interval. Các nghiệp vụ trạng thái và quyền được validate ở API dưới row lock.

Backup từng database độc lập bằng `pg_dump` trong container DB tương ứng. Private evidence volume cần backup cùng metadata Rental. Khôi phục phải giữ nguyên ID và JWT keys nếu cần giữ phiên đang hoạt động. Không dùng `docker compose down -v` trên dữ liệu cần giữ.

## Danh mục sản phẩm — migration 0004

`equipment_categories` sở hữu id UUID, code UNIQUE, name, description, status (CHECK ACTIVE/INACTIVE), created_at, updated_at. `equipment_types.category_id` NOT NULL có index và FK ON DELETE RESTRICT; brand và specifications JSONB ở cấp sản phẩm. Danh mục không sở hữu giá. Migration đọc 8 bản ghi mặc định từ data JSON, chuyển tên cũ sang FK và giữ tên tùy chỉnh cũ thành bản ghi LEGACY_* trước khi bỏ cột chữ category. Không xóa sản phẩm, unit, reservation, group hoặc dữ liệu ở database khác. API không hỗ trợ xóa danh mục.

Trước/sau migration trên dữ liệu hiện có đã so sánh hash của các cột nghiệp vụ cũ: 16 sản phẩm, 32 unit, 13 group, 15 reservation giữ nguyên (83.md và 86.md). Seed thêm bộ 35/96; đây không phải số tổng toàn DB sau khi giữ dữ liệu cũ. Alembic check cả ba service không phát hiện drift (91.md).
