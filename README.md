# Hệ thống cho thuê thiết bị âm thanh — SOA

Ứng dụng tiếng Việt gồm React/TypeScript/Vite, ba FastAPI service, ba PostgreSQL độc lập, SQLAlchemy/Alembic, Nginx, JWT RS256, Saga/outbox/worker và tích hợp VNPAY 2.1.0.

**Trạng thái:** có backend và frontend thực, đã kiểm thử REST/PostgreSQL/concurrency/recovery và IPN có chữ ký mô phỏng. **Chưa nghiệm thu VNPAY Sandbox thật** vì chưa có merchant credentials và URL IPN công khai. Không coi redirect, test mô phỏng hoặc build thành công là đã thanh toán thật hay hoàn thành toàn bộ điều kiện nghiệm thu.

## Chạy trên Windows / PowerShell

Cấu hình đã sẵn sàng: nhấp đúp **start.bat** ở thư mục gốc. File tự mở Docker Desktop nếu cần, đợi engine, build/khởi động các service và mở website theo APP_PORT trong .env. Không reset database hoặc ghi đè secrets. Khi chạy tự động có thể dùng `start.bat --no-browser --no-pause`.

Cần Python 3.12+, Docker Desktop Linux containers và Docker Compose hỗ trợ `!override` (cấu hình test/production). Node 24 dùng khi phát triển frontend cục bộ; Docker tự build frontend.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python infrastructure/scripts/bootstrap.py
docker compose up -d --build --wait
.venv\Scripts\python infrastructure/scripts/seed_demo.py
```

Mặc định cấu hình mới dùng Gateway **http://localhost** (cổng 80), Vite 5173, Rental 8001, Equipment 8002 và Payment 8003 trong mạng Docker; PostgreSQL giữ 5432, không publish các backend/database ra host. Máy hiện tại đang có xung đột cổng 80, nên `.env` dùng `APP_PORT=8001`: mở **http://localhost:8001**. Khi cổng 80 trống, đổi `APP_PORT=80`, `VNPAY_RETURN_URL=http://localhost/payment-return` và chạy lại `start.bat`. Vite đọc APP_PORT để proxy `/api`. Trang /login, /register độc lập; sau đăng nhập vẫn ở cùng Gateway.

Seed tạo **8 danh mục mặc định, 35 sản phẩm và 96 thiết bị vật lý** trong Equipment DB qua CLI của service sở hữu database. Dữ liệu minh họa có thương hiệu, thông số, giá/bồi thường mô phỏng và 35 ảnh SVG cục bộ. Seed dùng ID/mã ổn định và advisory lock, không sửa sản phẩm, tình trạng, giá hoặc lịch thuê cũ; chạy lại không tạo trùng. Dữ liệu cũ vẫn được giữ nên tổng số bản ghi có thể lớn hơn bộ seed. Tài khoản ADMIN và mật khẩu ngẫu nhiên nằm trong **`.secrets/demo-account.json`**, bị Git ignore; CUSTOMER đăng ký trên giao diện. Không chia sẻ file bí mật.


Tạo ADMIN bằng mật khẩu tự chọn:

```powershell
docker compose exec rental python -m app.manage create-admin --email your-admin@example.com
```

Không có tài khoản mặc định hardcode. Bootstrap chỉ tạo `.env`/RSA key khi chưa tồn tại và không thay thế key đã có. Không reset database khi khởi động. Để dừng mà giữ dữ liệu dùng `docker compose stop`; không dùng `down -v` với dữ liệu cần giữ.

## API và vận hành

Danh mục lưu trong `equipment_categories`; mỗi `equipment_types.category_id` tham chiếu một danh mục và có nhiều `equipment_units`. Migration `0004` chuyển trường chữ cũ sang FK, giữ sản phẩm/unit/lịch/snapshot và cả tên danh mục tùy chỉnh cũ. Không có bảng giá ở danh mục hay unit.

ADMIN mở **Danh mục sản phẩm** trong sidebar để tìm/thêm/sửa/ngừng/kích hoạt lại danh mục và xem số sản phẩm. Khi thêm/sửa sản phẩm, chọn danh mục từ API. CUSTOMER chỉ thấy danh mục đang hoạt động, có thể kết hợp lọc/tìm kiếm và xem mô tả/thông số/ảnh. Chọn ngày nhận/trả và kiểm tra khả dụng nằm trong giỏ thuê, không nằm ở trang danh mục. Ngừng danh mục chặn giữ chỗ cho đơn mới; các đơn đã có vẫn được xác nhận, gia hạn, bàn giao, trả, thanh toán và xử lý nghĩa vụ. Chi tiết triển khai và ma trận 20 kiểm tra: [quản lý danh mục](docs/CATEGORY_MANAGEMENT.md).

Frontend dùng Axios với đường dẫn tương đối `/api/auth/login`, `/api/auth/register` và `/api/auth/me`. Nginx chuyển tiếp tới Rental Service; frontend không ghi hostname/cổng backend. Các đường dẫn cũ `/api/rental/auth/...` vẫn được hỗ trợ.

Dữ liệu nghiệp vụ chính thức lưu ở backend/PostgreSQL. JWT lưu trong sessionStorage để giữ phiên trong tab; giỏ thuê nháp, số lượng, lịch nhận/trả và bộ lọc danh mục/tìm kiếm được lưu trong localStorage theo từng tài khoản để khôi phục khi tải lại. Trang vừa dùng được nhớ trong sessionStorage. Backend vẫn xác thực quyền, kiểm tra khả dụng và tính giá chính thức; dữ liệu nháp không phải kết quả giao dịch. Lỗi mạng/5xx khi khôi phục phiên hiển thị nút Thử lại và giữ token/trang hiện tại; chỉ 401 của token hiện tại mới xóa phiên; 403 giữ phiên và thông báo không đủ quyền. Sau đăng nhập lại, ứng dụng quay về trang đang làm thay vì luôn đưa về trang chủ. Mật khẩu không được lưu bởi mã ứng dụng.


- [Rental Swagger](http://localhost:8001/api/rental/docs)
- [Equipment Swagger](http://localhost:8001/api/equipment/docs)
- [Payment Swagger](http://localhost:8001/api/payment/docs)
- Health: `/api/rental/health`, `/api/equipment/health`, `/api/payment/health`.
- `docker compose ps` xem health; `docker compose logs --tail 100 rental` xem log worker.
- Database không mở port host. Evidence chỉ lưu private Docker volume; tải ảnh qua API có xác thực.
- Mỗi mutation nghiệp vụ có operation_id, trả 202 và endpoint theo dõi. Retry không tự biến timeout thành thất bại, không thay thiết bị sau hold expiry.

## Cấu hình VNPAY Sandbox thật

1. Nhập `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` vào `.env` cục bộ; không commit.
2. Đặt `VNPAY_RETURN_URL=https://your-host/payment-return`.
3. Cấu hình với VNPAY URL IPN **`https://your-host/api/payment/vnpay/ipn`**. Dùng HTTPS/tunnel hoặc reverse proxy công khai phù hợp; chỉ khai báo Return URL không đủ để nhận IPN.
4. Recreate Rental/Payment để nhận cấu hình: `docker compose up -d --force-recreate rental payment`.
5. Tạo đơn, thanh toán bằng tài khoản/thẻ Sandbox do VNPAY cung cấp, chờ IPN hợp lệ và Saga xác nhận, kiểm tra chứng từ. Phần nghiệm thu thanh toán thực đang tạm hoãn theo yêu cầu; không dùng VNPAY Refund API.

Thiếu credentials, Payment trả 503 khi tạo phiên; Rental giữ trạng thái chờ và retry đến khi hold hết hạn. Không có nút giả lập thanh toán trong ứng dụng. Hoàn tiền mới là chuyển khoản thủ công: CUSTOMER cung cấp tài khoản, ADMIN tiếp nhận, tự chuyển trong ứng dụng ngân hàng rồi ghi bằng chứng/xác nhận. Chi tiết tại [hướng dẫn hoàn tiền](docs/MANUAL_REFUNDS.md). Legacy gateway chưa rõ kết quả bị giữ NEEDS_REVIEW, không được hoàn thủ công lần nữa.

## Kiểm thử

Theo yêu cầu hiện tại, không lưu báo cáo kiểm thử ra file. Kết quả chỉ in trong terminal; các tệp báo cáo cũ đã được xóa. Các lệnh kiểm thử vẫn giữ exit code để phát hiện lỗi.

Test project **audio-rental-tests** dùng volume/database riêng, port 18090, một test secret ngẫu nhiên riêng. Callback VNPAY được ký mô phỏng; gọi mạng tới gateway thật bị tắt trong test project. Ba business API và PostgreSQL vẫn chạy thật, không dùng SQLite hoặc mock server để thay nghiệp vụ.

```powershell
.venv\Scripts\python infrastructure/scripts/test_stack.py up
.venv\Scripts\python infrastructure/scripts/test_stack.py infra
.venv\Scripts\python infrastructure/scripts/test_stack.py equipment
.venv\Scripts\python infrastructure/scripts/test_stack.py equipment-db
.venv\Scripts\python infrastructure/scripts/test_stack.py gateway
.venv\Scripts\python infrastructure/scripts/test_stack.py rental-db
.venv\Scripts\python infrastructure/scripts/test_stack.py sagas
.venv\Scripts\python infrastructure/scripts/test_stack.py recovery
.venv\Scripts\python infrastructure/scripts/test_stack.py migration
.venv\Scripts\python -m pytest tests/unit -v
npm.cmd test --prefix frontend
npm.cmd run build --prefix frontend
```

Frontend cục bộ: `npm install --prefix frontend`, `npm run dev --prefix frontend`. Vite chạy 5173 và proxy `/api` tới Gateway theo APP_PORT trong .env (mặc định 80, override local hiện tại 8001). Frontend unit tests dùng Axios mock cho auth và fetch stub cho nghiệp vụ; kiểm thử liên service/recovery dùng HTTP thật. Kiểm tra auth trên gateway đang chạy bằng `.venv\Scripts\python infrastructure/scripts/check_auth_gateway.py` (dùng tài khoản demo cục bộ).

Sau khi test stack đã chạy, có thể chạy toàn bộ regression tuần tự bằng `.venv\Scripts\python infrastructure/scripts/verify_regression.py`. Kết quả in trong terminal; script tiếp tục các phần độc lập nếu một phiên thất bại và trả exit code khác 0 khi có lỗi.

## Tài liệu

- [Checklist 12 mục hoàn thiện và triển khai web](KE_HOACH_HOAN_THIEN.md)
- [Kiến trúc và quyết định thiết kế](docs/architecture/README.md)
- [Vận hành, backup/restore, health, Linux/HTTPS và release](docs/operations.md)
- [Schema, migration và backup](docs/database/README.md)
- [API và idempotency](docs/api/README.md)
- [Kịch bản demo](docs/workflows/README.md)
- [Ma trận kiểm thử và giới hạn](docs/testing/README.md)
- [Tiến độ tám giai đoạn và kết quả bàn giao](docs/implementation-status.md)
- [Yêu cầu gốc](infrastructure/requirements-original.txt)

## Phạm vi và giới hạn

Đã triển khai các luồng đặt thuê, hold, xác nhận IPN, gia hạn toàn bộ, hủy trước bàn giao, thay cùng loại, bàn giao/điều chỉnh hạn trả, trả toàn bộ, bằng chứng hỏng/mất, tính công nợ, thanh toán gộp và PDF snapshot. Tên bảng được hợp nhất có chủ đích, xem tài liệu database.

Phần còn cần môi trường bên ngoài: nghiệm thu thanh toán Sandbox, đối soát giao dịch merchant và URL IPN HTTPS; đang tạm hoãn. Hoàn tiền dùng chuyển khoản thủ công, không cần nghiệm thu Refund API. Cấu hình local phục vụ đồ án. Đã có production override, TLS smoke test local và công cụ vận hành; server/domain, truy cập mạng ngoài và reboot server chưa được nghiệm thu.

## Hoàn thiện phiên làm việc và quản trị

ADMIN có Khách hàng (chỉ đọc), Thao tác hệ thống và Sức khỏe hệ thống. Các danh sách nghiệp vụ dùng phân trang backend mặc định 20, hỗ trợ tối đa 100 dòng/trang; tìm/lọc không tải toàn bộ dữ liệu về frontend. Ảnh sản phẩm nằm trong storage/product-images, ảnh bằng chứng giữ private.

Giỏ lưu theo tài khoản được đọc lại metadata/giá/khả dụng khi mở và trước xác nhận. Báo giá ký có thời hạn; backend đối chiếu giá dưới khóa trước khi phân bổ. Mất phản hồi giữ operation ID/payload; đăng nhập lại chỉ truy vấn, gửi lại cần thao tác rõ ràng. JWT giữ trong sessionStorage; nháp và bộ lọc ở localStorage theo tài khoản. Giờ chọn luôn là giờ Việt Nam.

Browser E2E: `npx --prefix frontend playwright install chromium`, rồi `npx --prefix frontend playwright test --config frontend/playwright.config.ts` sau khi test stack healthy. Xem checklist cho kết quả đã chạy; không coi build/component test là browser E2E. CI nằm ở .github/workflows/verify.yml; chưa có lần chạy GitHub Actions từ xa thì không coi workflow từ xa đã đạt.
