# Kiểm thử hợp đồng Echo Rent hiện tại

Chỉ dùng project cô lập `echo-revenue-tests` ở cổng 18094. Không chạy fixture/time travel trên bản chính. `TEST_MODE=true` nằm trong Compose test; các fixture từ chối môi trường không bật cờ này. Kết quả in terminal và cập nhật checklist hiện có, không tạo báo cáo Markdown mới.

```powershell
python infrastructure/scripts/test_stack.py up
python infrastructure/scripts/verify_regression.py
npx --prefix frontend playwright test --config frontend/playwright.config.ts
python infrastructure/scripts/backup/rehearsal.py
```

Chạy các lệnh trên lần lượt: recovery, browser và backup có chủ động dừng/restart container, không chạy đồng thời trên cùng project. Chạy `test_stack.py up` sau khi sửa source để image được cập nhật trước regression hoặc backup. Backup phải giữ đúng image đang chạy; nếu image không còn khôi phục được thì công cụ từ chối, không lấy image khác thay thế.

| Phạm vi | Mã kiểm thử hiện hành |
|---|---|
| Auth, JWT, phân quyền, nội bộ không public | tests/integration/test_infrastructure.py; tests/security |
| Khách hàng/phân trang/diagnostics | tests/integration/test_admin_pages.py; test_observability.py |
| Danh mục, báo giá, ảnh, retry upload | test_categories.py; test_cart_quotes.py; test_product_images.py; test_product_recovery.py |
| Tranh unit cuối, rollback phân bổ, custody, điều chỉnh hạn, thay unit | tests/integration/test_equipment.py; tests/equipment |
| Đặt/hủy không thanh toán; bàn giao/trả một lần; phí quá hạn, hai giờ miễn phí, hỏng/mất; đơn mới độc lập | tests/integration/test_offline_revenue.py |
| Replay đồng thời, không có gia hạn | tests/integration/test_business_replay.py |
| Mất ACK sau physical/revenue commit, biên bản không trùng | tests/rental/test_revenue_recovery.py |
| Revenue tắt, Rental restart, nghĩa vụ lưu bền vững và tự đồng bộ | tests/revenue_recovery_host.py |
| Chặn migration khi legacy pending, bảo toàn giá trị lịch sử và khóa ghi | tests/rental/test_migration_preservation.py; tests/revenue/test_archive_preservation.py |
| Top sản phẩm khi đổi tên/chuyển danh mục, snapshot lịch sử | tests/revenue/test_rankings.py |
| Ngày/tháng/quý/năm, timezone Việt Nam, chống trùng, Excel theo bộ lọc | tests/integration/test_offline_revenue.py |
| Quy tắc 30 phút, đặt trước 60 phút, chu kỳ 24 giờ, VND half-up | tests/unit/test_policy.py |
| Mã hóa/checksum/path traversal/image pin/retention/offsite giả lập/watchdog | tests/unit/test_snapshots.py; test_backup_schedule.py |
| Đúng DB sở hữu, replay migration, không schema drift | tests/migration_service.py qua test_stack.py migration |
| Giao diện, giỏ/phiên/intent, báo cáo lỗi và filter Revenue | frontend/src/*.test.ts(x) |
| Browser thật qua Nginx và ba service | frontend/e2e/offline-revenue.spec.ts; product-recovery.spec.ts |
| Snapshot nhất quán ba DB/kho ảnh và restore project mới | infrastructure/scripts/backup/rehearsal.py |
| TLS cục bộ, release/rollback tương thích và chặn schema sai | check_production.py; check_release.py |

Browser chạy 1920×1080, 1366×768, 768×1024, 390×844, bao gồm kiểm tra không tràn ngang. Các thao tác nghiệp vụ bình thường gọi API/DB thật; chỉ mô phỏng mất mạng/ACK ở các ca fault injection.

Các test IPN, payment expiry, gia hạn, công nợ và hoàn tiền thuộc hợp đồng đã nghỉ, được giữ tại infrastructure/legacy để truy xuất lịch sử. Không dùng chúng làm tiêu chí nghiệm thu luồng mới. Không có callback giả hay thanh toán mô phỏng trong bộ chạy hiện hành. Các kiểm tra bảo mật, đồng thời và tính nhất quán liên quan vẫn được giữ và cập nhật theo nghiệp vụ mới.

Số liệu đạt thực tế và giới hạn chưa kiểm chứng xem KE_HOACH_HOAN_THIEN.md; không cộng lượt chạy lại thành số ca duy nhất. Kiểm tra local không tự chứng minh GitHub Actions từ xa hoặc máy chủ public.


## Dữ liệu doanh thu demo trong DB local

Đã nạp gần một tháng: 05/11–03/12/2026, 100 mã đơn DEMO, 193 sự kiện, 256 dòng doanh thu, 39 sản phẩm và 8 danh mục. Đây là dữ liệu tổng hợp phục vụ báo cáo, được lưu thật trong revenue_db và cộng vào báo cáo; không tạo đơn Rental, khách hàng hoặc thay đổi tồn kho.

Đăng nhập ADMIN → Quản lý doanh thu → F5 → chọn từ 05/11/2026 đến 03/12/2026. Tìm mã `DEMO-20261105-20261203` để chỉ xem bộ mẫu. Mặc định trang chỉ chọn tháng hiện tại nên chưa hiển thị toàn bộ khoảng demo.

Đối chiếu: tiền thuê 175.790.000 đ; quá hạn 1.775.417 đ; doanh thu cho thuê 177.565.417 đ; bồi thường 26.650.000 đ; tổng ghi nhận 204.215.417 đ. Chọn Ngày có 29 mốc; Tháng có tháng 11 và 12; đổi cách gộp không làm đổi tổng trong cùng khoảng lọc. Top số thiết bị thuê: Amply karaoke Echo Sing 200, 18 thiết bị; top doanh thu cho thuê: Loa active Yamaha DBR12, 12.318.750 đ. Thử lọc từng danh mục, sản phẩm, loại khoản và tìm một mã đơn cụ thể như DEMO-20261105-20261203-0001.

Danh sách mặc định 20 dòng/trang có 13 trang. Excel với cùng bộ lọc có đủ 256 dòng chi tiết và bảy sheet; tổng phải khớp UI, không chỉ xuất trang hiện tại.

Công cụ `infrastructure/scripts/seed_revenue_demo.py` mặc định chỉ xem trước; `--apply` mới ghi và tự backup trước. Plan snapshot nằm trong storage/operations, không chứa credentials; chạy lại cùng ngày và cùng plan không nhân đôi dữ liệu. Không tự gọi seed từ start.bat. Không reset DB hoặc tắt trigger bất biến để nạp dữ liệu demo.
