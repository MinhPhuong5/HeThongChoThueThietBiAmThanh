# Vận hành Echo Rent

Giữ ba business service và ba database. Gateway local hiện ở `http://localhost:8001`; các cổng 8001/8002/8003 của business service và 5432 của PostgreSQL chỉ nằm trong Docker. Không dừng tiến trình đang chiếm cổng 80 của máy hiện tại.

## Dữ liệu và phiên làm việc

Backend là nguồn dữ liệu chính. JWT nằm trong sessionStorage. localStorage chỉ giữ bản nháp giỏ/lịch, bộ lọc và ý định nghiệp vụ theo ID tài khoản. Giá/trạng thái được đọc lại từ backend; giá thay đổi phải được xác nhận. Mỗi yêu cầu có ID và payload gốc bền vững; mất phản hồi không đồng nghĩa thất bại. Đăng nhập lại chỉ truy vấn trạng thái, không tự gửi POST.

Thời gian chọn lịch luôn được chuyển theo Asia/Ho_Chi_Minh (+07:00); DB lưu timestamptz. CUSTOMER không nhận mã/UUID thiết bị vật lý. HTTP 401 đưa về đăng nhập một lần; 403, mất mạng và 5xx giữ phiên và bản nháp.

Ảnh sản phẩm mới nằm trong `storage/product-images/`; test project dùng volume riêng. Seed chỉ sao chép ảnh chưa tồn tại, không ghi đè ảnh/sản phẩm/giá đã sửa. Upload mới tạo URL mới; không xóa ảnh cũ còn được dùng. Ảnh bằng chứng nằm trong private evidence volume, luôn tải qua API có xác thực.

## Backup và restore

Chạy bằng Python có dependencies trong requirements-dev.txt, ví dụ `.venv\Scripts\python` trên Windows hoặc `.venv/bin/python` trên Linux. Kết quả chỉ in terminal.

```powershell
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py backup
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py verify backups/echo-TIMESTAMP.erbackup
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py restore backups/echo-TIMESTAMP.erbackup --project echo-restore-practice --port 18091
```

Mặc định chỉ backup project kiểm thử. Backup ứng dụng local đang dùng:

```powershell
.venv\Scripts\python infrastructure/scripts/backup/snapshots.py backup --project audio-rental --compose docker-compose.yml
```

Script khóa theo project, dừng Gateway và cả ba business process/worker trước khi lấy bất kỳ dump nào. Khi tất cả writer đã dừng, script lấy pg_dump custom-format của ba DB và tar kho ảnh. Không coi ba dump độc lập là snapshot nhất quán nếu writer vẫn chạy. Các service đang chạy trước backup được khởi động lại trong finally; không tự bật thêm service đang chủ ý dừng.

Manifest chứa revision schema, số dòng từng bảng, image ID, checksum và hash từng file ảnh. Dump được kiểm tra bằng pg_restore --list; archive được giải mã và xác minh lại trước retention. File `.erbackup` dùng AES-256-GCM, key riêng trong `.secrets/backup.key`; không chứa key giải mã, RSA private key hoặc cấu hình bí mật. Mất key thì không giải mã được. Lưu bản sao key/RSA/env ở nơi quản lý bí mật riêng, không cùng archive và không đưa lên Git.

Mặc định giữ 7 bản gần nhất và một bản mỗi tuần trong 4 tuần; chỉ dọn bản cũ sau khi bản mới đã được xác minh. `--daily`, `--weekly` thay chính sách; `--offsite /mounted/offsite` hoặc BACKUP_OFFSITE_DIR sao chép archive mã hóa đến đích do người vận hành cung cấp và đối chiếu checksum. Chưa cấu hình đích ngoài máy thì không có bảo đảm chống mất toàn bộ máy.

Restore chỉ nhận project **mới** có tiền tố `echo-restore-`; từ chối nếu đã có container hoặc volume của project. Không có chế độ ghi đè DB đang dùng và không có lệnh downgrade. Ba DB được khôi phục vào volume mới, đối chiếu toàn bộ row counts/revision và hash ảnh trước khi bật worker. Các business service/DB của môi trường restore chỉ ở network internal và gateway network calls bị tắt. Riêng Nginx có network edge để phục vụ cổng restore bind localhost; không có forward proxy ra ngoài. Có thể dùng `--env-file` và `--secrets-dir` để chọn cấu hình/khóa phục hồi đã chuẩn bị riêng. Các image ID trong manifest phải có trên máy đích; lưu/pull/load image phiên bản phù hợp trước.

RPO mục tiêu 24 giờ và RTO mục tiêu 60 phút là mục tiêu vận hành. Thời gian restore thực tế chỉ được ghi trong checklist sau khi chạy thử. Chỉ sao chép backup ra ngoài máy và kiểm tra phục hồi định kỳ mới đủ để đánh giá RPO thực.

Lịch hằng ngày trên server dùng UTC: cron `0 20 * * *` tương ứng 03:00 hôm sau tại Việt Nam. Lệnh chạy từ thư mục dự án, dùng Python venv, truyền `--project echo-rent-production --env-file .env.production --compose docker-compose.yml --compose docker-compose.production.yml`. Chuyển stderr/stdout vào hệ thống log của server; cảnh báo khi exit khác 0. Chưa tự cài lịch trên máy người dùng.

## Health, log và xử lý sự cố

ADMIN mở **Sức khỏe hệ thống** và **Thao tác hệ thống**. Metrics nội bộ yêu cầu service token và bị Gateway chặn. Mỗi service chỉ thống kê database mình sở hữu; Rental tổng hợp qua REST, không đọc DB khác.

Log JSON ghi timestamp/service/level/request ID/operation ID/loại nghiệp vụ/thời gian/kết quả; không ghi body, query string, mật khẩu, header xác thực hoặc ảnh bằng chứng. Request ID truyền qua Gateway và REST; worker dùng operation ID. Docker json-file mặc định 10 MB × 3 file/container, chỉnh DOCKER_LOG_MAX_SIZE/DOCKER_LOG_MAX_FILES.

Ngưỡng ALERT_WORKER_SECONDS, ALERT_SAGA_SECONDS, ALERT_RETRY_ATTEMPTS, ALERT_DISK_WARNING_PERCENT, ALERT_DISK_CRITICAL_PERCENT, ALERT_ERROR_RATE và ALERT_BACKUP_HOURS có thể cấu hình. Mặc định đĩa 80% cảnh báo, 90% nghiêm trọng. CPU/RAM là số đo cgroup/container; CPU có thể vượt 100% khi dùng nhiều core. Metrics HTTP là cửa sổ trong process và khởi tạo lại khi restart, không phải hệ thống lưu chuỗi thời gian lâu dài. Worker heartbeat áp dụng cho worker nghiệp vụ Rental/Equipment; phần hạ tầng service còn lại chỉ đo sức khỏe kỹ thuật.

Khi gặp lỗi: tra request/operation ID, xem service/DB health, worker age và next retry; khôi phục kết nối rồi theo dõi cùng ID. Không tạo Saga mới hay ép trạng thái để giải quyết thao tác chưa rõ kết quả. Đĩa gần đầy: di chuyển backup đã xác minh ra đích riêng, xem dung lượng log và ảnh; không xóa volume hoặc bằng chứng đang tham chiếu. Backup lỗi: giữ bản cũ, sửa quyền/key/dung lượng, chạy verify và restore thử lại. Ngưỡng cảnh báo chỉ hiển thị trong admin; chưa tích hợp gửi thông báo ra dịch vụ bên ngoài.

Đo tải chỉ dùng project test:

```powershell
.venv\Scripts\python infrastructure/scripts/load_test.py --seconds 10 --levels 10 25 50 100
```

Các mức tải dùng tài khoản/sản phẩm riêng, ghi RPS/mean/P50/P95/P99/lỗi/timeout/CPU/RAM/kết nối DB/backlog ra terminal. 409 nghiệp vụ được tách khỏi lỗi hệ thống. Script ngừng tăng tải khi lỗi hệ thống vượt 10% hoặc RAM container vượt 90%; không suy ra sức tải server công khai từ laptop này. Không gửi tải ra hệ thống bên ngoài.

## Chuẩn bị Linux và HTTPS

Chuẩn bị server Linux do người dùng cung cấp. Cài Docker Engine và Compose plugin theo [hướng dẫn Docker cho Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Docker có quy tắc firewall riêng; kiểm tra cả firewall host và cổng publish theo [tài liệu Docker về packet filtering](https://docs.docker.com/engine/network/packet-filtering-firewalls/). Chỉ mở 80/443 công khai; SSH giới hạn nguồn quản trị. Không publish các DB/business port.

Đặt source tại `/srv/echo-rent`, tạo venv/dependencies, sao chép `.env.production.example` thành `.env.production`, dùng bí mật mới của server. Chuẩn bị RSA public/private PEM, thư mục ảnh, thư mục backup và quyền truy cập cho tài khoản vận hành; không chép dữ liệu local lên server tự động. Đặt SECRETS_DIR, PRODUCT_IMAGES_DIR và TLS_DIR đúng đường dẫn. DOMAIN_NAME phải trỏ đến server. TLS_DIR cần `fullchain.pem` và `privkey.pem` hợp lệ cho domain; gia hạn certificate bằng công cụ của môi trường rồi reload Nginx. Certificate tự ký trong check_production.py chỉ phục vụ test localhost.

```bash
python infrastructure/scripts/check_production.py
python infrastructure/scripts/release.py deploy --version 2026.11.29-rc1
docker compose -p echo-rent-production --env-file .env.production -f docker-compose.yml -f docker-compose.production.yml ps
```

Production override giữ cổng nội bộ, dùng image tag phiên bản, tách bước migration khỏi startup app, HTTPS và redirect HTTP. release.py khóa phiên triển khai, backup bản đang chạy, dừng writer, chạy migration tuần tự trong từng DB với advisory lock, kiểm tra revision tương thích rồi bật app và kiểm tra health. Bước lỗi giữ bảo trì; không âm thầm downgrade DB. Chọn version mới và thêm hợp đồng schema đã review vào infrastructure/releases/compatibility.json; không tái sử dụng tag của release đã xác minh.

Rollback dùng `release.py rollback --version VERSION_DA_XAC_MINH`; chỉ chạy khi có release record/image ID đúng và schema hiện tại nằm trong hợp đồng tương thích. Không có release record hoặc schema khác thì từ chối. Không tự đổi schema hoặc tự khôi phục đè dữ liệu. Muốn thay đổi schema không tương thích phải lập migration tiến hoặc quy trình khôi phục có phê duyệt riêng.

Sau khi có server/domain: kiểm tra DNS/TLS, các luồng người dùng từ mạng khác, reboot rồi health, backup và restore test. Chưa thực hiện các bước đó thì không coi đã triển khai server. Các file chuẩn bị không phải bằng chứng nghiệm thu vận hành công khai.

## CI

`.github/workflows/verify.yml` chạy dependency check, Compose/Docker build, tests backend/frontend/policy/security, migration/recovery, browser thật trên bốn viewport và backup/restore riêng. Secrets sinh tạm trong runner; không dùng DB production. Workflow giữ exit code lỗi và không bỏ qua test thất bại. Chỉ kết quả Actions thực sự chạy trên GitHub mới chứng minh CI từ xa đạt; chạy cùng lệnh local không thay thế bằng chứng đó.

Kiểm thử hai worker dùng worker phụ trong tests/extra_worker.py: Rental chỉ nhận BOOKING/EXTENSION/HANDOVER/REPLACE/RETURN và không chạy financial housekeeping; Equipment chỉ chạy hold expiration. Không suy ra rằng có thể tăng replica toàn bộ service có worker tài chính từ kết quả kiểm thử này.

Xác minh mật khẩu dùng AUTH_MAX_HASH_JOBS (mặc định 4) để giới hạn CPU/RAM; tham số Argon2 không thay đổi. Rental đóng giao dịch đọc tài khoản trước khi kiểm tra mật khẩu. SQL timing chỉ lưu thời gian execute trong process/window 5 phút giới hạn 10.000 mẫu, không lưu SQL hoặc tham số. Số CPU/RAM trong load test là đỉnh được lấy mẫu khoảng 2–3 giây, không phải đo liên tục từng thời điểm.
