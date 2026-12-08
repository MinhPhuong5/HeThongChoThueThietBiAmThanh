# Danh sách lệnh thao tác với Docker (Echo Rent)

## 1. Khởi động & Dừng hệ thống

- Lệnh để khởi động toàn bộ hệ thống (tự build lại nếu có sửa code): `docker compose up -d --build --wait`
- Lệnh để khởi động hệ thống mà không build lại: `docker compose up -d`
- Lệnh để dừng toàn bộ hệ thống (giữ nguyên dữ liệu DB và ảnh): `docker compose stop`
- Lệnh để khởi động lại toàn bộ hệ thống sau khi stop: `docker compose start`
- Lệnh để khởi động lại nhanh tất cả container đang chạy: `docker compose restart`
- Lệnh để dừng và xóa container (giữ nguyên volume dữ liệu): `docker compose down`
- **Lưu ý**: KHÔNG dùng `docker compose down -v` nếu muốn giữ lại dữ liệu database và ảnh sản phẩm.

## 2. Build lại từng service sau khi sửa code

- Lệnh để build lại và cập nhật riêng Frontend: `docker compose up -d --build frontend`
- Lệnh để build lại và cập nhật riêng Equipment Service: `docker compose up -d --build equipment`
- Lệnh để build lại và cập nhật riêng Rental Service: `docker compose up -d --build rental`
- Lệnh để build lại và cập nhật riêng Revenue Service: `docker compose up -d --build revenue`
- Lệnh để build lại và cập nhật cùng lúc Equipment và Frontend: `docker compose up -d --build equipment frontend`
- Lệnh để build lại không dùng cache (khi sửa dependency hoặc lỗi build): `docker compose build --no-cache`

## 3. Kiểm tra trạng thái & Xem log

- Lệnh để xem danh sách container và trạng thái đang chạy: `docker compose ps`
- Lệnh để xem log toàn bộ hệ thống (theo dõi trực tiếp): `docker compose logs -f`
- Lệnh để xem log 100 dòng gần nhất của Nginx Gateway: `docker compose logs --tail=100 nginx`
- Lệnh để xem log trực tiếp của Rental Service: `docker compose logs -f rental`
- Lệnh để xem log trực tiếp của Equipment Service: `docker compose logs -f equipment`
- Lệnh để xem log trực tiếp của Revenue Service: `docker compose logs -f revenue`
- Lệnh để kiểm tra cấu hình Nginx: `docker compose exec nginx nginx -t`
- Lệnh để tải lại cấu hình Nginx mà không cần restart container: `docker compose exec nginx nginx -s reload`

## 4. Thao tác quản trị bên trong container

- Lệnh để tạo tài khoản ADMIN mới (nhập mật khẩu khi được hỏi): `docker compose exec rental python -m app.manage create-admin --email admin@example.com`
- Lệnh để mở shell bên trong Rental Service: `docker compose exec rental sh`
- Lệnh để mở shell bên trong Equipment Service: `docker compose exec equipment sh`
- Lệnh để mở shell bên trong Revenue Service: `docker compose exec revenue sh`
- Lệnh để kết nối vào PostgreSQL `rental_db`: `docker compose exec rental-db psql -U rental -d rental_db`
- Lệnh để kết nối vào PostgreSQL `equipment_db`: `docker compose exec equipment-db psql -U equipment -d equipment_db`
- Lệnh để kết nối vào PostgreSQL `revenue_db`: `docker compose exec revenue-db psql -U revenue -d revenue_db`

## 5. Dọn dẹp & Môi trường Test

- Lệnh để dọn các image cũ không còn dùng (không xóa dữ liệu volume): `docker image prune -f`
- Lệnh để chạy stack kiểm thử (project `echo-revenue-tests`, cổng 18094): `docker compose -p echo-revenue-tests -f docker-compose.yml -f docker-compose.test.yml up -d --build --wait`
- Lệnh để dừng và xóa toàn bộ stack kiểm thử (chỉ xóa volume của bản test): `docker compose -p echo-revenue-tests -f docker-compose.yml -f docker-compose.test.yml down -v`
