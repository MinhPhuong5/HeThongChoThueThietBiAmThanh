# Echo Rent

Đồ án SOA cho thuê thiết bị âm thanh: React, FastAPI, PostgreSQL, Nginx và Docker Compose. Kiến trúc hiện tại áp dụng từ 03/12/2026.

## Khởi động

Nhấp đúp `start.bat`. Gateway hiện tại là **http://localhost:8001**; đăng nhập và các chức năng dùng cùng địa chỉ. Cổng nội bộ: Rental 8001, Equipment 8002, Revenue 8003. Database không công khai ra host.

Cài mới:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python infrastructure/scripts/bootstrap.py
docker compose up -d --build --wait
```

Tạo ADMIN bằng CLI của Rental (nhập mật khẩu khi được hỏi):

```powershell
docker compose exec rental python -m app.manage create-admin --email admin@example.com
```

Tài khoản demo đã có được giữ nguyên trong `.secrets/demo-account.json`; CUSTOMER đăng ký trên website. Danh mục hiện có gồm 80 sản phẩm thật; nguồn tên/ảnh nằm trong `infrastructure/data/web-products-20261204.json`. Khởi động không reset hoặc reseed dữ liệu. Dừng bằng `docker compose stop`, không dùng `down -v` với dữ liệu cần giữ.

## Ba dịch vụ

| Dịch vụ | Database riêng | Trách nhiệm |
|---|---|---|
| Rental | rental_db | Tài khoản, khách hàng, đơn thuê, biên bản, bằng chứng, Saga/outbox |
| Equipment | equipment_db | Danh mục, sản phẩm, unit vật lý, giá, lịch và tình trạng |
| Revenue | revenue_db | Sổ ghi nhận doanh thu bất biến, báo cáo và Excel |

Mỗi dịch vụ chỉ đọc/ghi database của mình. REST nội bộ có service token, gateway chặn `/internal/`. JWT RS256 phân quyền ADMIN/CUSTOMER.

Đặt thuê phân bổ thiết bị và xác nhận ngay, giữ lịch đến khi bàn giao/hủy. Không có thời hạn thanh toán 10 phút. Khách thanh toán trực tiếp khi nhận thiết bị; hệ thống không theo dõi tiền thực thu.

Bàn giao ghi RENTAL; trả thiết bị ghi OVERDUE và COMPENSATION nếu phát sinh. Doanh thu cho thuê = RENTAL + OVERDUE; bồi thường được tách riêng. Không có gia hạn, công nợ, hoàn tiền, QR hoặc giao dịch ngân hàng trong luồng mới. Muốn tiếp tục thuê phải đặt đơn độc lập.

ADMIN có báo cáo ngày/tháng/quý/năm, biểu đồ thời gian/cơ cấu, top sản phẩm theo số thiết bị thuê và doanh thu cho thuê, lọc danh mục/sản phẩm/mã đơn/loại khoản, phân trang và xuất `.xlsx` theo cùng bộ lọc. Ngày báo cáo theo Asia/Ho_Chi_Minh.

## Kiểm thử

```powershell
.venv\Scripts\python infrastructure/scripts/test_stack.py up
.venv\Scripts\python infrastructure/scripts/verify_regression.py
npx --prefix frontend playwright test --config frontend/playwright.config.ts
```

Test chạy trong project `echo-revenue-tests`, gateway 18094, volume riêng. `TEST_MODE=true` chỉ có trong Compose test. Kết quả in terminal; checklist tại `KE_HOACH_HOAN_THIEN.md`. Mã và bộ test thanh toán/gia hạn đã nghỉ được dọn bỏ. `infrastructure/legacy` chỉ còn schema SQL và cấu hình dùng khi kiểm tra migration/khôi phục snapshot cũ.

## Dữ liệu và vận hành

Migration mới: Rental `0006`, Equipment `0008`, Revenue `rev0002`. Cài cũ cần backup và kiểm tra pending trước khi chuyển đổi; không chỉ đổi tên service rồi chạy trên volume cũ. Công cụ `revenue_cutover.py` kiểm tra snapshot, đóng writers, từ chối đơn/thao tác cũ chưa giải quyết và bảo toàn số dòng. Snapshot trước chuyển đổi đã được giữ lại.

Payment DB cũ được đổi tên thành revenue_db trên cùng volume; toàn bộ bảng cũ nằm trong schema `legacy_payment` chỉ đọc. Tên vật lý volume `_payment-db` và `_payment-refund-evidence` được giữ để tránh bỏ mất dữ liệu; đây không phải service đang chạy. Các bảng tài chính/gia hạn cũ của Rental cũng được giữ, không tạo doanh thu mới từ lịch sử.

```powershell
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py backup --project audio-rental --compose docker-compose.yml
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py restore backups/FILE.erbackup --project echo-restore-demo --port 18095
```

Backup AES-GCM gồm ba DB và kho ảnh, kiểm tra checksum và số dòng; restore chỉ cho project mới, không ghi đè bản chạy chính. Snapshot Payment cũ chỉ restore để kiểm tra DB cô lập, không khởi động worker nghiệp vụ cũ. Không rollback Revenue về mã Payment.

Chi tiết: [Kiến trúc](docs/architecture/README.md), [Nghiệp vụ và demo](docs/workflows/README.md), [API](docs/api/README.md), [Database](docs/database/README.md), [Vận hành](docs/operations.md).
