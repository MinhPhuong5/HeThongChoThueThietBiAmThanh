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

Mã và các test IPN, payment expiry, gia hạn, công nợ và hoàn tiền thuộc hợp đồng đã nghỉ đã được xóa. infrastructure/legacy chỉ giữ schema SQL cần cho test bảo toàn dữ liệu lịch sử và cấu hình restore DB từ snapshot cũ. Không có callback giả hay thanh toán mô phỏng trong bộ chạy hiện hành. Các kiểm tra bảo mật, đồng thời và tính nhất quán liên quan vẫn được giữ và cập nhật theo nghiệp vụ mới.

Số liệu đạt thực tế và giới hạn chưa kiểm chứng xem KE_HOACH_HOAN_THIEN.md; không cộng lượt chạy lại thành số ca duy nhất. Kiểm tra local không tự chứng minh GitHub Actions từ xa hoặc máy chủ public.


## Danh mục sản phẩm thật và dữ liệu báo cáo hiện tại

Bộ mẫu cũ đã được thay theo yêu cầu ngày 04/12/2026. Có 80 sản phẩm thật thuộc 8 danh mục kinh doanh, mỗi danh mục 10 mẫu; 80 ảnh web lưu trong kho ảnh hệ thống, Số lượng kho đã điều chỉnh ngày 05/12/2026: 354 unit đang hoạt động; loa/micro/phụ kiện 5–10 chiếc/mẫu, nhóm còn lại 2–4 chiếc/mẫu, riêng ba mẫu có 1 chiếc để thử hết hàng. Tên, model và ảnh cùng một sản phẩm nguồn. Giá thuê 30.000–290.000 đ/24 giờ là giá tạm, có thể sửa ở Thiết bị & bảng giá. Không lấy giá bán trên web làm giá thuê.

Danh sách đối chiếu nguồn trang sản phẩm, trang danh mục, URL ảnh gốc, SHA-256, ảnh đã lưu và giá tạm nằm trong `infrastructure/data/web-products-20261204.json`. Ảnh được lấy từ các trang công khai của Thomann, không dùng ảnh AI. UI hiển thị toàn bộ ảnh bằng object-fit: contain để không cắt thiết bị.

Đã xóa 54 sản phẩm cũ, 146 unit cũ, 13 đơn thuê mẫu và các lịch/Saga liên quan, 193 sự kiện/256 dòng doanh thu mẫu cũ; bỏ danh mục DEMO_WORKFLOW. Giữ 12 tài khoản đăng nhập và schema tài chính legacy. Snapshot trước thay đổi giao hàng: `backups/echo-20261204T141249156730-audio-rental.erbackup` (80 sản phẩm, 256 dòng doanh thu) và `backups/echo-20261204T134315783643-audio-rental.erbackup` (danh mục mới trước nạp doanh thu). Snapshot sau bổ sung giao hàng đã xác minh: `backups/echo-20261205T033434438134-audio-rental.erbackup`.

Doanh thu mẫu mới dùng 80 sản phẩm thật trong DB, giai đoạn 05/11–03/12/2026. Vào Quản lý doanh thu, chọn khoảng này, tìm `DEMO-SHIP-20261105-20261203`, bấm Lọc. Đây là dữ liệu báo cáo mẫu lưu thật trong Revenue DB, không phải đơn đặt thuê thực của khách và không tạo lịch giữ thiết bị.

Đối chiếu toàn khoảng: tiền thuê 170.890.000 đ; quá hạn 1.651.665 đ; doanh thu cho thuê 172.541.665 đ; bồi thường 17.190.000 đ; phí giao hàng 3.000.000 đ; tổng ghi nhận 192.731.665 đ. Có 100 mã đơn báo cáo mẫu, 193 sự kiện, 455 dòng chi tiết; Excel bảy sheet phải khớp tổng và đầy đủ các dòng. Chọn Ngày có 29 mốc, Tháng có tháng 11 và tháng 12; Quý/Năm không đổi tổng trong cùng khoảng.

Nút Lọc mới áp dụng lựa chọn; Excel dùng bộ lọc đã áp dụng và tên file mô tả khoảng ngày, cách gộp, phạm vi và giờ xuất Việt Nam. Chọn danh mục chỉ hiện sản phẩm có lịch sử doanh thu trong danh mục đó; sản phẩm từng chuyển danh mục có thể thuộc cả hai danh mục lịch sử.

Để thử nghiệp vụ thật, đăng nhập CUSTOMER rồi tự tạo đơn với sản phẩm mới; ADMIN theo dõi lịch, bàn giao khi đến giờ và nhận trả theo quy trình. Các tài khoản demo.user01@echo-rent.local đến demo.user04@echo-rent.local vẫn đăng nhập được bằng mật khẩu trong `.secrets/workflow-demo-accounts.json`, nhưng các đơn mẫu cũ của họ đã xóa.

Plan doanh thu hiện hành nằm tại `storage/operations/revenue-demo-audio-rental-2026-11-05-2026-12-03.json`, prefix DEMO-SHIP. Chạy lại seed doanh thu với cùng plan có kiểm replay, không nhân đôi sự kiện. Các plan/snapshot bộ cũ, công cụ reset danh mục một lần, bộ seed sản phẩm giả và báo cáo lịch sử đã dọn bỏ. Công cụ tải nguồn ảnh còn giữ để có thể tải lại theo manifest; không chạy tự động từ start.bat. Một ảnh SVG fixture vẫn dùng trong browser test; catalogue thật chỉ dùng ảnh đã upload.

Backup ngoài máy là tùy chọn: khi chưa cấu hình sẽ không hiện cảnh báo. Các cảnh báo backup local lỗi/quá hạn hoặc bản sao ngoài máy đã cấu hình nhưng chưa xác minh vẫn hoạt động.

## Kiểm tra địa chỉ và giao hàng (05/12/2026)

Bộ báo cáo mẫu trước đã được thay bằng bộ có địa chỉ cho đủ 100 mã đơn; mỗi HANDOVER có shipping_fee=30000, RETURN không tính lại ship. Có 199 dòng phân bổ SHIPPING theo sản phẩm, tổng 3.000.000 đ; đây vẫn chỉ là 100 khoản phí theo đơn. Excel hiện có bảy sheet, 455 dòng chi tiết; mọi dòng có địa chỉ mẫu và tổng 192.731.665 đ. Dữ liệu mẫu không phải đơn đặt thuê thực.

Để thử luồng thật: CUSTOMER thêm sản phẩm vào giỏ, chọn lịch, nhập địa chỉ (10–500 ký tự), kiểm tra tiền thuê + 30.000 đ rồi xác nhận. Tải lại giỏ trước khi đặt phải giữ địa chỉ theo tài khoản; user khác không dùng chung bản nháp. Thiếu địa chỉ hoặc cố gửi shipping_fee=0 qua API bị từ chối. ADMIN xem địa chỉ/phí trong Quản lý đơn thuê, bàn giao khi đến giờ; Revenue ghi ship một lần. Nhận trả và retry không tạo thêm phí giao hàng.

Các ca này nằm trong tests/integration/test_delivery.py, test_offline_revenue.py, frontend/src/cart-quote.test.tsx, intents.test.ts và browser offline-revenue.spec.ts.

## Mô tả thiết bị (05/12/2026)

80 sản phẩm hiện hành có mô tả tiếng Việt 73–87 từ/model, tham khảo trang thông tin thực tế tương ứng. Nội dung và URL đối chiếu lưu ở infrastructure/data/product-descriptions-20261205.json. Nội dung lưu trong equipment_types.description hiện có, không tạo cột hay service mới, không tự nhập lại khi khởi động.

CUSTOMER mở chi tiết sản phẩm để xem phần Mô tả sản phẩm dưới giá thuê, trước thông số. ADMIN vào Thiết bị & bảng giá, Chỉnh sửa, ô Mô tả để cập nhật; form Thêm loại thiết bị cũng có ô này. API hiện hành hỗ trợ chuỗi tối đa 5000 ký tự. Chỉ sửa description trong đợt bổ sung; ảnh, giá, trạng thái, thông số, kho và dữ liệu nghiệp vụ giữ nguyên.

## Ảnh sản phẩm trong giao diện admin (06/12/2026)

Ảnh được tra theo ID từ danh sách Equipment hiện hành (bao gồm sản phẩm ngừng hoạt động), dùng chung trong bộ nhớ của phiên admin, không lưu thêm bản sao vào Rental/Revenue DB. Bảng thiết bị/thiết bị vật lý, lịch thuê, đơn thuê, bàn giao/trả/thay, lịch sử/bảo trì và các bảng sản phẩm doanh thu có ảnh tương ứng. Select gốc có ảnh xem trước bên cạnh khi chọn. Tên snapshot trong đơn/doanh thu vẫn giữ nguyên, thiếu ảnh hoặc ảnh lỗi có biểu tượng thay thế.

API admin schedule bổ sung type_id để nối chính xác với ảnh, không ghép theo tên và không thay schema. Kiểm thử chỉ mở xem các đơn chính, không bấm hoàn tất bàn giao/trả; ca UI bàn giao/thay dùng fixture trạng thái trong trình duyệt nếu không có đơn CONFIRMED.
