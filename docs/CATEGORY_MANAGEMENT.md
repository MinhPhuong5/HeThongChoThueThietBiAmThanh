# Quản lý danh mục sản phẩm Echo Rent

> Các tham chiếu báo cáo bên dưới chỉ là lịch sử; tệp đã xóa. Kết quả hiện tại in terminal và được tóm tắt tại KE_HOACH_HOAN_THIEN.md.

> Cập nhật theo yêu cầu người dùng: đã xóa các tệp báo cáo và ngừng tạo báo cáo file. Các số báo cáo bên dưới chỉ là ghi chú lịch sử; kết quả kiểm thử mới chỉ in trong terminal.

Ngày triển khai: 2026-11-27. Yêu cầu gốc: [requirements-categories.txt](../infrastructure/requirements-categories.txt).

## Đã triển khai

- [x] Ba cấp dữ liệu trong Equipment DB: `equipment_categories` → `equipment_types.category_id` → `equipment_units.type_id`.
- [x] 8 danh mục mặc định từ file dữ liệu seed/migration, không đặt danh sách danh mục trong logic frontend/backend.
- [x] ADMIN xem, tìm theo tên/mã, thêm, sửa, ngừng/kích hoạt lại; hiển thị số sản phẩm; không có DELETE.
- [x] ADMIN chọn danh mục từ API khi tạo/sửa sản phẩm, sửa thương hiệu/thông số và lọc kho theo danh mục.
- [x] CUSTOMER xem danh mục ACTIVE, kết hợp category_id và từ khóa tên, xem mô tả, thương hiệu, thông số, hình, giá/ngày; chọn số lượng vào giỏ; chọn lịch và xem khả dụng trong giỏ thuê.
- [x] Lịch nhận/trả chỉ được chọn trong giỏ thuê; giỏ nháp/lịch và bộ lọc được lưu localStorage theo tài khoản để khôi phục giao diện theo yêu cầu mới. Backend vẫn là nguồn dữ liệu chính thức. JWT tiếp tục nằm trong sessionStorage theo yêu cầu giữ phiên trước đó.
- [x] Equipment chặn hold mới khi category INACTIVE. Category row lock phối hợp với việc đổi trạng thái. Retry hold đã tạo vẫn nhận kết quả cũ; đơn cũ vẫn xác nhận/gia hạn/thay thế/bàn giao/trả và xử lý nghĩa vụ như trước.
- [x] Public category/catalog/detail/availability không trả unit_id, mã vật lý hoặc allocations. DTO CUSTOMER của Rental tiếp tục được kiểm tra riêng.
- [x] Migration giữ sản phẩm, unit, group snapshot và reservation cũ; các danh mục chữ tùy chỉnh được chuyển thành danh mục LEGACY, không xóa dữ liệu.
- [x] Seed idempotent 35 sản phẩm/96 unit, không sửa dữ liệu đã có; ảnh SVG tự tạo lưu cục bộ, không phụ thuộc URL ảnh ngoài.

## Cách dùng

Mở `http://localhost:8001` trên máy hiện tại và đăng nhập ADMIN bằng tài khoản trong `.secrets/demo-account.json`. Chọn **Danh mục sản phẩm** để quản lý danh mục. Màn hình **Thiết bị & bảng giá** có bộ lọc danh mục; form sản phẩm có danh mục, thương hiệu, thông số (mỗi dòng `tên: giá trị`), mô tả, ảnh, giá thuê và bồi thường.

Khách đăng nhập, chọn danh mục hoặc Xem tất cả, tìm và thêm sản phẩm vào giỏ. Trong giỏ thuê, chọn lịch nhận/trả để kiểm tra số lượng khả dụng qua Equipment API. Giá tại giỏ là tạm tính; backend vẫn quyết định giá, phân bổ, lịch và kết quả tạo đơn.

Chạy lại seed:

```powershell
.venv\Scripts\python infrastructure/scripts/seed_demo.py
```

Script tạo ADMIN cục bộ nếu chưa có rồi gọi CLI seed bên trong Equipment Service; chỉ service sở hữu database thực hiện truy vấn/ghi dữ liệu đó. Mỗi sản phẩm/unit seed có UUID ổn định; mã unit được chuẩn hóa và duy nhất. Advisory lock ngăn hai seed chạy đồng thời tạo trùng. Nếu tên/mã xung đột dữ liệu khác, seed bỏ qua và báo `conflicts_skipped`, không ghi đè.

## Dữ liệu seed

| Mã | Danh mục | Sản phẩm | Unit |
|---|---|---:|---:|
| SPEAKER | Loa | 6 | 18 |
| MICROPHONE | Micro | 5 | 20 |
| AMPLIFIER | Thiết bị khuếch đại | 4 | 8 |
| MIXER | Bàn trộn âm thanh | 4 | 8 |
| PROCESSOR | Thiết bị xử lý âm thanh | 4 | 8 |
| PLAYER | Thiết bị phát âm thanh | 3 | 6 |
| RECORDING | Thiết bị thu âm | 4 | 8 |
| ACCESSORY | Phụ kiện âm thanh | 5 | 20 |
| **Tổng bộ seed** | | **35** | **96** |

Sản phẩm mang tên và thương hiệu mô phỏng Echo Audio, có thông số cơ bản, hình minh họa SVG theo nhóm sản phẩm, giá thuê/bồi thường mô phỏng. Đây không phải thông số hay báo giá thương mại của hãng thực tế. Các sản phẩm/unit đã tồn tại trước đó được giữ lại, nên **35/96 là kích thước bộ seed, không phải tổng toàn database**.

Trước migration, máy có 16 sản phẩm, 32 unit, 13 group và 15 reservation. Hash các cột nghiệp vụ cũ của bốn nhóm này không thay đổi sau migration, trước khi thêm seed (83.md/86.md). Seed production lần đầu thêm 35/96 (92.md), lần hai thêm 0/0 (93.md), không có xung đột.

## API

Tất cả route dưới đây qua prefix Gateway `/api/equipment`.

| Method | Path | Quyền/chức năng |
|---|---|---|
| GET | /categories?q=... | Danh mục ACTIVE, đếm sản phẩm active |
| GET | /admin/categories?q=... | ADMIN: tất cả trạng thái, đếm toàn bộ sản phẩm |
| POST | /admin/categories | ADMIN: tạo code/name/description/status |
| PUT | /admin/categories/{id} | ADMIN: sửa |
| PATCH | /admin/categories/{id}/status | ADMIN: ACTIVE hoặc INACTIVE |
| GET | /catalog?category_id=...&q=... | Lọc và tìm tên sản phẩm |
| GET | /catalog/{id} | Chi tiết sản phẩm active thuộc danh mục active |
| GET | /availability?type_id=...&start_at=...&end_at=... | Số lượng khả dụng; không trả mã/unit |
| GET | /admin/types?category_id=...&q=... | ADMIN: lọc kho theo danh mục và tên |
| POST/PUT | /admin/types, /admin/types/{id} | Sản phẩm nhận category_id hợp lệ, brand, specifications và các trường giá cũ |

Category code UNIQUE; trùng mã trả 409, mã sai/trống trả 422. category_id không tồn tại khi tạo/sửa sản phẩm trả 422. Sửa/trạng thái danh mục không tồn tại trả 404. CUSTOMER gọi ADMIN trả 403; chưa đăng nhập trả 401. Không có API xóa vật lý danh mục. Schema có FK RESTRICT bảo vệ tham chiếu.

Nginx đã có route `/api/equipment/` chuyển tiếp toàn bộ các API này tới Equipment Service, không cần thêm business service hoặc database. API internal tiếp tục bị chặn tại Gateway.

## Cấu hình cổng và giới hạn

| Thành phần | Cổng |
|---|---:|
| Nginx trong container, cấu hình mặc định host | 80 |
| Vite development | 5173 |
| Rental / Equipment / Payment trong Docker | 8001 / 8002 / 8003 |
| PostgreSQL mỗi container | 5432 |
| Gateway host override trên máy này | **8001** |

Thử bind host 80 thất bại vì cổng đang được sử dụng; đã ghi ở 85.md. Không dừng tiến trình ngoài phạm vi dự án để lấy cổng. `.env.example` và Compose giữ mặc định 80; `.env` cục bộ dùng APP_PORT=8001, VNPAY_RETURN_URL tương ứng. Khi host 80 trống, đổi hai biến này và chạy lại start.bat. Vite đọc APP_PORT cho proxy; mọi request frontend là URL tương đối, không gọi trực tiếp cổng backend. Không publish backend/database ra host.

VNPAY Sandbox thật vẫn chưa thể nghiệm thu do chưa có merchant credentials và IPN HTTPS công khai. Các bài thanh toán/hoàn tiền bên dưới dùng chữ ký mô phỏng trong test project cô lập; không khẳng định giao dịch Sandbox thật.

## Ma trận 20 kiểm tra bắt buộc

| # | Nội dung | Bằng chứng đạt |
|---:|---|---|
| 1 | Tạo danh mục | 88.md |
| 2 | Chỉnh sửa danh mục | 88.md |
| 3 | Trùng mã, gồm hai request đồng thời | 88.md |
| 4 | Sản phẩm với danh mục hợp lệ | 88.md |
| 5 | Danh mục không tồn tại/trống | 88.md |
| 6 | Lọc theo danh mục | 88.md, 95.md |
| 7 | Tìm theo tên sản phẩm | 88.md, 95.md |
| 8 | Kết hợp tìm kiếm/lọc | 88.md, 94.md, 95.md |
| 9 | Ngừng hoạt động danh mục | 88.md |
| 10 | Kích hoạt lại danh mục | 88.md |
| 11 | Chặn hold mới và booking Saga mới | 88.md, 100.md |
| 12 | Giữ snapshot/cam kết cũ, tiếp tục gia hạn/bàn giao/trả | 88.md, 100.md |
| 13 | CUSTOMER/ADMIN, truy cập vô danh | 88.md, 97.md |
| 14 | Đúng 8 nhóm/35 sản phẩm/96 unit và metadata/ảnh | 90.md, 92.md, 95.md |
| 15 | Seed nhiều lần, giữ giá/tình trạng đã sửa | 90.md, 93.md |
| 16 | Migration không mất dữ liệu cũ; không schema drift | 83.md, 86.md, 91.md |
| 17 | Không lộ mã/unit qua API CUSTOMER | 88.md, 105.md |
| 18 | Phân bổ theo mã tăng dần | 88.md |
| 19 | Hồi quy chính sách, auth, Saga, thanh toán, công nợ, receipt, recovery | 97–102.md, 105.md |
| 20 | Frontend, API Gateway, build/deploy | 94.md, 95.md, 103.md, 104.md |

Frontend: **28 test đạt** ở 104.md; build/deploy cuối ở 103.md. Các nhóm backend/security: 18 bài category/equipment, 5 bài Equipment DB/seed, 12 bài infra/auth, 10 bài Payment, 3 bài Rental DB, 6 bài Saga (105.md), 20 bài policy/security. Alembic có 9 kiểm tra; recovery có 4 kiểm tra bổ sung. Kiểm thử UI tự động dùng Axios/fetch mock; kiểm thử backend/Saga chạy HTTP và PostgreSQL thật. Kiểm tra Gateway đọc dữ liệu và tải đủ 35 ảnh thật. Không tuyên bố đã kiểm tra trực quan mọi màn hình trình duyệt.

## File tạo và sửa

**Database/backend mới:** `services/equipment-service/alembic/versions/0004_equipment_categories.py`, `alembic/data/0004_categories.json`, `app/categories.py`, `app/seed.py`, `app/data/demo_catalogue.json`.

**Database/backend sửa:** `services/equipment-service/app/models.py`, `app/main.py`, `services/common/runtime.py`, Dockerfile của cả ba service. Không đổi thuật toán nghiệp vụ Rental/Payment; chỉ đổi cổng/URL nội bộ của các service đó.

**Frontend:** tạo `frontend/src/categories.tsx`, `categories.test.tsx`, 35 SVG trong `frontend/public/demo/products/`; sửa `App.tsx`, `admin.tsx`, `catalog.tsx`, `api.ts`, `context.tsx`, `components.tsx`, `styles.css`, `App.test.tsx`, `vite.config.ts`.

**Vận hành/tài liệu:** sửa Compose, Nginx, `.env.example`, `.env` cục bộ (không commit), start.bat, seed_demo.py, check_auth_gateway.py, test_stack.py; tạo check_category_migration.py, check_categories_gateway.py, requirements-categories.txt; cập nhật README, API/database/architecture docs, checklist, mục lục báo cáo.

**Kiểm thử mới:** `tests/integration/test_categories.py`, `tests/equipment/test_seed.py`. **Kiểm thử sửa:** `tests/integration/conftest.py`, `tests/integration/test_equipment.py`, `tests/integration/test_sagas.py`, `tests/equipment/test_database.py`, `tests/migration_service.py`, `tests/recovery_stock.py`, `tests/hide_legacy_fixtures.py`; cập nhật theo FK danh mục và cổng mới. Không chạy script retire fixtures lên dữ liệu production trong lần triển khai này.

## Báo cáo mới và lỗi đã xử lý

Báo cáo phiên triển khai nằm ở **81.md đến 105.md**, từng file được nối vào mục lục (tệp lịch sử đã xóa), không ghi đè báo cáo cũ.

- 81.md thất bại do TypeScript trạng thái select; đã sửa, 82.md build đạt.
- 85.md thất bại do host port 80 đang bận; 89.md khôi phục bản chạy bằng override 8001. Đây vẫn là giới hạn môi trường.
- 96.md có 5 bài cũ đạt, bài mới thất bại vì assertion đòi thông báo chi tiết trong khi Saga chủ động trả thông báo 409 tổng quát. Không sửa thuật toán Saga; sửa assertion đúng hợp đồng và chạy lại toàn bộ lifecycle mới ở 100.md, đạt; chạy lại cả 6 bài Saga ở 105.md đều đạt.
- Các báo cáo khác trong dải này đạt. Những cảnh báo deprecation FastAPI/Starlette và pytest cache trên volume chỉ đọc không làm test thất bại; chưa nâng cấp framework ngoài phạm vi danh mục.


### Danh sách từng báo cáo

| Số | Phiên kiểm tra | Giai đoạn | Kết quả | File |
|---|---|---|---|---|
| 81 | Category management frontend compilation | 7 | FAILED | 81.md (tệp lịch sử đã xóa) |
| 82 | Normalized categories frontend compile | 7 | PASSED | 82.md (tệp lịch sử đã xóa) |
| 83 | Capture existing equipment data before normalized category migration | 7 | PASSED | 83.md (tệp lịch sử đã xóa) |
| 84 | Normalized category management frontend regression | 7 | PASSED | 84.md (tệp lịch sử đã xóa) |
| 85 | Deploy normalized categories migration and requested SOA ports | 7 | FAILED | 85.md (tệp lịch sử đã xóa) |
| 86 | Verify pre-existing data after category migration | 7 | PASSED | 86.md (tệp lịch sử đã xóa) |
| 87 | Isolated test stack build and health | 1 | PASSED | 87.md (tệp lịch sử đã xóa) |
| 88 | Category API creation filtering authorization lifecycle and existing hold preservation | 7 | PASSED | 88.md (tệp lịch sử đã xóa) |
| 89 | Restore running gateway with local port override after port 80 conflict | 7 | PASSED | 89.md (tệp lịch sử đã xóa) |
| 90 | Equipment PostgreSQL constraints and 35-product 96-unit idempotent seed | 7 | PASSED | 90.md (tệp lịch sử đã xóa) |
| 91 | Alembic schema drift and database independence | 8 | PASSED | 91.md (tệp lịch sử đã xóa) |
| 92 | Seed production catalogue without overwriting existing business data | 7 | PASSED | 92.md (tệp lịch sử đã xóa) |
| 93 | Production seed replay creates no duplicate products or units | 7 | PASSED | 93.md (tệp lịch sử đã xóa) |
| 94 | Frontend category administration availability and gateway integration tests | 7 | PASSED | 94.md (tệp lịch sử đã xóa) |
| 95 | Live gateway categories filters seed counts and 35 image assets | 7 | PASSED | 95.md (tệp lịch sử đã xóa) |
| 96 | Real REST Saga workflows with simulated signed IPN - NOT real Sandbox | 3-6 | FAILED | 96.md (tệp lịch sử đã xóa) |
| 97 | Isolated real service infrastructure and authentication | 1 | PASSED | 97.md (tệp lịch sử đã xóa) |
| 98 | Isolated VNPAY IPN signature and refund simulations - NOT real Sandbox | 4 | PASSED | 98.md (tệp lịch sử đã xóa) |
| 99 | Immutable receipts and operation target idempotency | 6 | PASSED | 99.md (tệp lịch sử đã xóa) |
| 100 | Inactive category real rental Saga rejection and existing paid order extension handover return | 7 | PASSED | 100.md (tệp lịch sử đã xóa) |
| 101 | Container restart and network failure Saga recovery - simulated IPN | 8 | PASSED | 101.md (tệp lịch sử đã xóa) |
| 102 | Policy and repository security regression after category integration | 8 | PASSED | 102.md (tệp lịch sử đã xóa) |
| 103 | Final category management frontend tests production build and deployment | 7 | PASSED | 103.md (tệp lịch sử đã xóa) |
| 104 | Final frontend category selection metadata preservation and role session regression | 7 | PASSED | 104.md (tệp lịch sử đã xóa) |
| 105 | Final complete rental Saga regression with inactive-category lifecycle | 7 | PASSED | 105.md (tệp lịch sử đã xóa) |
