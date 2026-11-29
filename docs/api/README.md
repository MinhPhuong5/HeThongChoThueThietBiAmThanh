# API

Swagger: `/api/rental/docs`, `/api/equipment/docs`, `/api/payment/docs`. Các đường dẫn dưới đây tương đối với prefix service. API ADMIN dùng Bearer JWT role ADMIN. API internal dùng X-Service-Token, chỉ có trong mạng Docker.

| Rental | Mục đích |
|---|---|
| POST /auth/register, /auth/login; GET /auth/me | Tài khoản và JWT |
| POST /rentals | Tạo booking Saga; chọn type_id + quantity |
| GET /rentals, /rentals/{id} | DTO theo vai trò và quyền sở hữu |
| POST /rentals/{id}/extensions, /cancel | Gia hạn toàn bộ / hủy trước bàn giao |
| POST /admin/rentals/{id}/handover, /replace, /return | Bàn giao, thay cùng loại, trả toàn bộ |
| POST /admin/rentals/{id}/evidence?unit_id=... | Upload multipart ảnh |
| GET /evidence/{id} | Tải ảnh có phân quyền |
| GET /debts; POST /debts/pay | Công nợ và phiên thanh toán gộp |
| GET /receipts, /receipts/{id}/pdf | Snapshot và chứng từ PDF |
| GET /operations/{id} | Trạng thái thao tác và retry |
| GET /admin/dashboard, /admin/operations | Theo dõi vận hành |
| POST /internal/payment-events | Nhận event đã xác thực từ Payment |

| Equipment | Mục đích |
|---|---|
| GET /categories?q=... | Danh mục ACTIVE và số sản phẩm đang hoạt động |
| GET /admin/categories?q=...; POST /admin/categories | Danh sách/tìm kiếm/thêm danh mục (ADMIN) |
| PUT /admin/categories/{id}; PATCH /admin/categories/{id}/status | Sửa hoặc đổi ACTIVE/INACTIVE; không có DELETE |
| GET /catalog?category_id=...&q=...; GET /catalog/{id}, /availability | Lọc/tìm sản phẩm và khả dụng, không chứa unit identity |
| GET/POST /admin/types; PUT /admin/types/{id} | Loại, giá, bồi thường, ngừng hoạt động |
| GET/POST /admin/units; PUT /admin/units/{id} | Unit, mã chuẩn hóa và bảo trì |
| GET /admin/schedule, /admin/units/{id}/history | Lịch và lịch sử |
| POST /internal/holds | Phân bổ nguyên tử, hold 10 phút |
| GET /internal/groups/{id} | Đối soát hold |
| POST /internal/groups/{id}/confirm, /release | Xác nhận/giải phóng |
| POST /internal/orders/{id}/release, /extend, /replace, /handover, /return | Điều khiển từ Rental |

| Payment | Mục đích |
|---|---|
| POST /internal/payments | Tạo URL VNPAY với giá từ Rental |
| GET /internal/payments/{id} | Trạng thái để Rental đối soát |
| GET /vnpay/ipn | IPN chữ ký HMAC SHA512, amount và merchant check |
| POST /internal/refunds; GET /internal/refunds/{id} | Nghĩa vụ hoàn tiền và đối soát |
| GET /admin/payments, /admin/refunds | Theo dõi tài chính |

Mutation quan trọng nhận operation_id do client tạo, không tái dùng ID cho payload, loại thao tác hoặc đơn khác. Rental trả HTTP 202 cùng operation_id; poll GET operations để phân biệt tiếp nhận với hoàn tất. HTTP 409 biểu thị xung đột nghiệp vụ; HTTP 422 dữ liệu không hợp lệ; HTTP 401/403 xác thực/phân quyền. POST payment nội bộ thiếu cấu hình trả 503 và Saga retry đến khi hết giữ chỗ.

Danh mục: POST/PUT nhận `code`, `name`, `description`, `status` (ACTIVE hoặc INACTIVE). Mã danh mục duy nhất và theo mẫu `[A-Z][A-Z0-9_]+`; trùng mã trả 409, ID không tồn tại trả 404 khi sửa danh mục. Sản phẩm POST/PUT bắt buộc `category_id` hợp lệ; ID không tồn tại trả 422. Thông tin sản phẩm gồm `brand`, `specifications` (object tên: giá trị), mô tả, ảnh và giá/bồi thường; `category` dạng chữ đã được thay bằng FK. Danh mục đã ngừng không xuất hiện ở public categories/catalog/detail/availability và bị chặn ở internal holds trước khi phân bổ đơn mới. Retry của hold cũ vẫn trả kết quả đã lưu. API gia hạn/confirm/bàn giao/trả các cam kết cũ không bị chặn bởi trạng thái danh mục. Toàn bộ các route Equipment đi qua `/api/equipment/...` trên Nginx; frontend không gọi trực tiếp cổng 8002.

## API vận hành và phân trang

GET /api/rental/admin/customers và /{customer_id}: chỉ ADMIN, chỉ đọc. Danh sách hỗ trợ search, status, has_debt, sort_by/sort_order, page/page_size. Trả số đơn/tổng đang thuê/công nợ bằng aggregate; không có hash/password/JWT.

Các danh sách rentals/debts/receipts/admin/operations, equipment catalog/admin/types/admin/units/admin/schedule và lịch sử trả `{items,page,page_size,total,total_pages}`. Mặc định 20, tối đa 100; sort field dùng allowlist, ID làm tiêu chí phụ. customer_id chỉ ADMIN xem tài khoản khác; CUSTOMER luôn bị giới hạn chủ sở hữu. Tổng công nợ được trả riêng, không cộng từ trang hiện tại.

POST /api/equipment/cart/quote nhận items và cặp lịch tùy chọn. Metadata/issue luôn được giữ theo từng dòng; chỉ lịch hợp lệ và đủ kho mới có quote_token, hết hạn sau 2 phút. Tạo booking mới cần token đúng giỏ/lịch/rate; retry lịch sử dùng cùng operation_id/payload để lấy trạng thái cũ. Không tạo lại ID chỉ vì timeout.

POST /api/equipment/admin/types/{id}/image chỉ ADMIN; multipart JPEG/PNG/WebP tối đa 5 MB/20 megapixel, xác minh nội dung và lưu WebP với tên mới. GET /api/equipment/media/products/{filename} là ảnh sản phẩm công khai; ảnh bằng chứng vẫn có xác thực qua Rental.

GET /api/rental/admin/system và /admin/operations/{operation_id} chỉ ADMIN. /internal/metrics yêu cầu service token và Gateway trả 404; không có API ép kết quả hoặc sửa transaction thủ công. Client có thể truyền X-Request-ID/X-Operation-ID; ID được kiểm tra định dạng, log không ghi request body hoặc thông tin xác thực.
