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

Event Revenue: source_id, order_id, customer_id, stage (HANDOVER/RETURN), occurred_at có timezone, total số nguyên, lines. Mỗi line có kind (RENTAL/OVERDUE/COMPENSATION/SHIPPING), amount nguyên dương, product_id/name, category_id/name, daily_rate chốt, quantity (chỉ RENTAL có số lượng). Tổng lines phải đúng total. HANDOVER nhận RENTAL và SHIPPING, có delivery_address và shipping_fee; tổng SHIPPING phải bằng shipping_fee. RETURN không nhận RENTAL/SHIPPING và shipping_fee bằng 0; khoản 0 không tạo line. Event RETURN không phí vẫn lưu dấu chống trùng.

Báo cáo và Excel dùng chung filter: start/end (YYYY-MM-DD, inclusive ngày Việt Nam), category_id, product_id, kind, search (mã đơn). Report/export thêm grain=day|month|quarter|year. Entries thêm page>=1 và page_size<=100. Export toàn bộ kết quả lọc, không chỉ trang hiện tại; giới hạn 100.000 dòng, thu hẹp khoảng ngày nếu vượt. XLSX ghi tên dưới dạng chuỗi, không thực thi công thức từ dữ liệu sản phẩm.

Report trả summary (rental, overdue, compensation, shipping, rental_revenue, total, quantity), periods, products, categories, top_quantity, top_revenue và timezone. Top quantity là số thiết bị thuộc các lần bàn giao, không phải số ngày thuê; doanh thu xếp hạng gồm tiền thuê và quá hạn, không gồm bồi thường hoặc giao hàng. Phí giao hàng phân bổ theo tỷ trọng đơn giá × số lượng của từng sản phẩm, làm tròn bằng phần dư lớn nhất; tổng theo sản phẩm/danh mục vẫn đúng phí của đơn. Khi lọc riêng SHIPPING, không đưa dòng 0 vào top thuê hoặc top doanh thu cho thuê. Lọc danh mục để xem top trong danh mục, bỏ lọc để xem toàn bộ.

Các route payment/IPN/callback/pay/debts/receipts/refunds/extensions không có trong luồng mới, trả 404. Dữ liệu legacy chỉ lưu để tra cứu lịch sử, không gửi callback hoặc kích hoạt worker cũ.

Đặt thuê yêu cầu delivery_address đã trim, dài 10–500 ký tự. Không nhận shipping_fee từ client. Báo giá ký HMAC có shipping_fee=30000, rental_total và total; Rental kiểm phí trong báo giá và tự lưu phí cố định 30.000 đ một lần cho đơn, không theo ngày, số lượng hay khoảng cách. Order API trả delivery_address, shipping_fee, rental_total, total. Revenue entries trả delivery_address; Excel chi tiết thêm cột địa chỉ, các sheet tổng hợp thêm khoản shipping. Thông tin địa chỉ do Rental chốt khi tạo đơn và gửi snapshot sang Revenue, không truy vấn chéo DB.

Báo giá giỏ trả stock_count (tồn vật lý) và max_quantity (giới hạn số lượng thuê). Có lịch hợp lệ thì max_quantity chỉ đếm unit vừa còn trong kho vừa trống lịch; không có lịch vẫn kiểm trần tồn kho. Vượt giới hạn thì rentable=false, không cấp quote_token. Danh mục/chi tiết và giỏ dùng giới hạn này, cộng cả số đã có trong giỏ; API cấp phát vẫn khóa và kiểm lại để ngăn đặt trùng.
