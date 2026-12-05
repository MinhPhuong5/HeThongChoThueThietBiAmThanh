# Vận hành Echo Rent — Revenue

Local Gateway giữ cổng 8001. `start.bat` hoặc `docker compose up -d --build --wait` khởi động đúng Rental, Equipment, Revenue, frontend, nginx và ba PostgreSQL riêng. Không mở backend/DB ra host. Cài mới cần bootstrap secrets; ADMIN tạo qua CLI Rental. Không reset/reseed khi khởi động.

Cấu hình `.env`: APP_PORT, RENTAL_DB_PASSWORD, EQUIPMENT_DB_PASSWORD, REVENUE_DB_PASSWORD, INTERNAL_TOKEN. RSA private key chỉ mount Rental; các service khác chỉ có public key. Production dùng `.env.production.example`, phiên bản image bất biến và TLS. Secrets không commit; cổng nội bộ 8001/8002/8003.

`/admin/system` đo ba service, DB connections/query timing, worker Rental/Equipment, disk, retry queue và trạng thái backup. Revenue không có periodic worker vì ghi nhận là REST đồng bộ vào ledger; retry nằm ở Rental REVENUE_SYNC. `/admin/operations` lọc Đồng bộ doanh thu để xem pending/retry. Không bấm bàn giao/trả lại khi Revenue tắt; chờ worker đồng bộ. Payload/fingerprint/secret không đưa ra diagnostics.

Migration phải đi tới Rental 0006, Equipment 0008, Revenue rev0002. `release.py` dùng compatibility.json và từ chối rollback sang kiến trúc Payment trước khi dừng writers. Database chỉ forward migration, không downgrade. Bản triển khai cũ cần `revenue_cutover.py` với config nguồn được bảo vệ và backup cũ đã xác thực; công cụ từ chối pending legacy, không tự hủy/xác nhận.

Backup: `python infrastructure/scripts/backup/snapshots.py backup --project audio-rental --compose docker-compose.yml`. Công cụ dừng ingress và writers, dump ba DB (cả legacy_payment), snapshot ảnh, pin image, xác thực AES-GCM/checksum, rồi khởi động lại writers kể cả khi lỗi. Giữ khóa `.secrets/backup.key` và cặp RSA an toàn, tách bản sao lưu khóa khỏi archive. Không gửi bí mật vào chat/log.

Restore: `python infrastructure/scripts/backup/snapshots.py restore backups/FILE.erbackup --project echo-restore-new --port 18095`. Chỉ chấp nhận project mới; kiểm toàn bộ số dòng, revision và hash file trước khi mở app. Snapshot Payment cũ chỉ khôi phục DB/kho ảnh trong mạng cô lập để tra cứu, không khởi động business worker cũ. Không ghi đè bản chính. Thư mục sản phẩm và evidence không bao giờ bị xóa để reset test.

Tên vật lý volume payment-db/refund-evidence là vùng giữ dữ liệu cũ, không phải dịch vụ thanh toán còn chạy. Revenue đọc/ghi các bảng public mới; legacy_payment có trigger khóa ghi. Ảnh hoàn tiền cũ được mount read-only, không public qua frontend/nginx.

`backup/scheduled_run.py` và `backup/schedule.py` vẫn dùng được với backup Revenue; timeout watchdog chỉ khởi động lại container thuộc job bị gián đoạn. Chưa tự cài lịch OS, đích offsite hoặc dịch vụ ngoài ứng dụng. Copy cùng ổ là diễn tập, không phải offsite thật.

CI chạy bootstrap, stack test echo-revenue-tests:18094, regression, browser và diễn tập restore. Chạy từ xa/server/domain thật cần môi trường riêng; kiểm tra TLS cục bộ không thay thế nghiệm thu server công khai.
