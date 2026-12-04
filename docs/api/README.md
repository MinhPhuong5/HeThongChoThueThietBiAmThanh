# Hợp đồng REST hiện tại

Gateway cùng origin, đường dẫn tương đối `/api/auth`, `/api/rental`, `/api/equipment`, `/api/revenue`. `/internal/` bị chặn ở gateway. JWT RS256 cho user; `X-Service-Token` cho REST nội bộ. Swagger từng service trong mạng Docker tại `/docs` và `/openapi.json`.

| Nhóm | API chính | Quyền |
|---|---|---|
| Auth | POST /api/auth/register, /login; GET /me | Public / JWT |
| Đơn | POST/GET /api/rental/rentals; GET /rentals/{id} | Chủ đơn / ADMIN |
| Hủy | POST /api/rental/rentals/{id}/cancel | Chủ đơn / ADMIN, trước bàn giao |
| Thực hiện | POST /api/rental/admin/rentals/{id}/handover, /return, /replace | ADMIN |
| Bằng chứng | POST /admin/rentals/{id}/evidence; GET /evidence/{id} | ADMIN upload; chủ đơn / ADMIN xem |
| Theo dõi | GET /operations/{id}; /admin/operations; /admin/system | Chủ thao tác / ADMIN |
| Danh mục/ảnh/thiết bị | /api/equipment/categories, /catalog, /availability, /cart/quote, /admin/* | Public đọc; ADMIN sửa |
| Doanh thu | GET /api/revenue/admin/report, /entries, /options, /export | ADMIN |
| Internal Equipment | POST /internal/reservations, /internal/orders/{id}/release, /handover, /return, /replace | Service token |
| Internal Revenue | POST /internal/events | Service token |

Mutation Rental trả 202 với operation_id; GET operation để chờ COMPLETED/FAILED. Gửi lại cùng ID + payload không làm lại nghiệp vụ. Dùng ID khác hoặc payload khác khi replay business event Revenue bị 409.

Event Revenue: source_id, order_id, customer_id, stage (HANDOVER/RETURN), occurred_at có timezone, total số nguyên, lines. Mỗi line có kind (RENTAL/OVERDUE/COMPENSATION), amount nguyên dương, product_id/name, category_id/name, daily_rate chốt, quantity (chỉ RENTAL có số lượng). Tổng lines phải đúng total. HANDOVER chỉ nhận RENTAL; RETURN không nhận RENTAL; khoản 0 không tạo line. Event RETURN không phí vẫn lưu dấu chống trùng.

Báo cáo và Excel dùng chung filter: start/end (YYYY-MM-DD, inclusive ngày Việt Nam), category_id, product_id, kind, search (mã đơn). Report/export thêm grain=day|month|quarter|year. Entries thêm page>=1 và page_size<=100. Export toàn bộ kết quả lọc, không chỉ trang hiện tại; giới hạn 100.000 dòng, thu hẹp khoảng ngày nếu vượt. XLSX ghi tên dưới dạng chuỗi, không thực thi công thức từ dữ liệu sản phẩm.

Report trả summary (rental, overdue, compensation, rental_revenue, total, quantity), periods, products, categories, top_quantity, top_revenue và timezone. Top quantity là số thiết bị thuộc các lần bàn giao, không phải số ngày thuê; doanh thu xếp hạng gồm tiền thuê và quá hạn, không gồm bồi thường. Lọc danh mục để xem top trong danh mục, bỏ lọc để xem toàn bộ.

Các route payment/IPN/callback/pay/debts/receipts/refunds/extensions không có trong luồng mới, trả 404. Dữ liệu legacy chỉ lưu để tra cứu lịch sử, không gửi callback hoặc kích hoạt worker cũ.
