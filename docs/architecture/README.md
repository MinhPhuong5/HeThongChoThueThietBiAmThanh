# Kiến trúc SOA Echo Rent

Đúng ba business service, REST và database riêng; không truy vấn chéo database.

```mermaid
flowchart LR
 C[React] --> G[Nginx Gateway host 8001]
 G --> R[Rental :8001]
 G --> E[Equipment :8002]
 G --> V[Revenue :8003]
 R -->|REST service token| E
 R -->|REST durable revenue event| V
 R --> RD[(rental_db)]
 E --> ED[(equipment_db)]
 V --> VD[(revenue_db)]
```

Rental sở hữu orchestration, không tự sửa bảng Equipment/Revenue. Equipment giữ exclusion constraint chống trùng lịch và kiểm tra custody. Revenue sở hữu các fact đã chốt và tổng hợp bằng SQL trên chính revenue_db. Frontend chỉ giữ phiên, giỏ/draft, bộ lọc và intent để khôi phục, không thay thế nguồn dữ liệu backend.

Đặt thuê/hủy dùng Rental + Equipment. Bàn giao/trả dùng cả ba service. Equipment được tái sử dụng ở bốn quy trình; Revenue nhận RENTAL khi bàn giao và phí chính thức khi trả.

Mỗi thao tác dùng ID ổn định + fingerprint; PostgreSQL advisory locks tuần tự hóa yêu cầu cùng thao tác/đơn. Không giữ transaction DB trong lúc gọi REST. Equipment lưu kết quả cùng physical update nên timeout có thể replay.

Rental commit trạng thái đơn, biên bản và Saga REVENUE_SYNC/outbox trong cùng transaction. Sync là thao tác riêng, không khóa các bước vật lý tiếp theo. Revenue gián đoạn không đảo ngược bàn giao/trả; worker retry backoff, trạng thái chờ có ở Thao tác hệ thống. Revenue khóa business key, unique(order,stage), unique(source,kind,product), kiểm fingerprint và sổ bất biến để chống trùng sau mất phản hồi.

Payment, phiên giữ chỗ chờ thanh toán, gia hạn, công nợ và hoàn tiền không có trong kiến trúc đang hoạt động. Mã và migration cũ chỉ nằm trong vùng lưu trữ lịch sử. Không có service thứ tư, message broker, giao dịch xuyên database hoặc API ngân hàng.
