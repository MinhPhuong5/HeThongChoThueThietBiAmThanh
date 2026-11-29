# Kiểm tra dữ liệu tại frontend — 2026-11-27

## Quy định hiện tại — 2026-11-29

JWT chỉ lưu trong sessionStorage. Theo yêu cầu khôi phục trải nghiệm của người dùng, bản nháp giỏ/lịch, bộ lọc và intent được giữ trong localStorage theo ID tài khoản. Backend vẫn là nguồn dữ liệu chính; metadata/rate/trạng thái được refresh khi mở giỏ và trước xác nhận, báo giá có chữ ký và kiểm tra giá khi giữ chỗ. Không lưu password, private key, internal token hoặc bí mật của server ở frontend. 401 chỉ hết phiên của đúng token đã gửi; 403/5xx/network giữ phiên. Đăng nhập lại không tự gửi POST.

Các đoạn bên dưới là lịch sử những lần thay đổi trước; không dùng quy định cũ chưa lưu nháp để phủ định yêu cầu đã được người dùng thay thế.


> Các tham chiếu báo cáo bên dưới chỉ là lịch sử; tệp đã xóa. Kết quả hiện tại in terminal và được tóm tắt tại KE_HOACH_HOAN_THIEN.md.

## Cập nhật mới nhất: khôi phục trạng thái làm việc theo yêu cầu người dùng

Frontend được phép lưu trạng thái làm việc: token trong sessionStorage; giỏ nháp, số lượng, lịch nhận/trả và bộ lọc trong localStorage theo user ID; đường dẫn vừa dùng trong sessionStorage. Dữ liệu này phục vụ khôi phục giao diện, backend/PostgreSQL vẫn quyết định giá, khả dụng, quyền và kết quả giao dịch. Lỗi mạng/5xx không xóa phiên; chỉ backend trả 401/403 mới yêu cầu đăng nhập lại, có giữ trang đích. 34 test frontend đạt, gồm khôi phục nháp sau remount, phân tách tài khoản, storage hỏng/bị chặn, retry lỗi mạng và quay lại giỏ thuê sau đăng nhập. Không tạo báo cáo file.

## Lịch sử quy định sau đính chính trước đó

Dữ liệu nghiệp vụ vẫn lưu ở backend/PostgreSQL. Theo yêu cầu giữ phiên làm việc, JWT được phép lưu riêng trong `sessionStorage`; không lưu tài khoản, mật khẩu, danh mục, đơn thuê hay công nợ vào browser storage. Tải lại trang trong cùng tab khôi phục đăng nhập bằng cách gọi `/api/auth/me`; backend từ chối phiên thì frontend xóa token và mở đăng nhập. Đăng xuất cũng xóa token. Đây là cơ chế bearer token, chưa phải session lưu phía server.

Thanh bên có vùng menu cuộn riêng và vùng tài khoản cố định ở dưới, với nút có chữ **Đăng xuất**. 23 test đạt tại `test-reports/69.md`; build/deploy tại `test-reports/68.md`. Test bao gồm khôi phục admin qua backend, phiên hết hạn và xóa token khi đăng xuất. Chưa kiểm chứng trực quan admin trên trình duyệt trong lượt sửa này.

## Lịch sử kiểm tra trước đính chính

Các mục dưới ghi nhận kết quả lượt kiểm tra trước; các kết luận về token chỉ nằm trong RAM và phải đăng nhập lại sau tải trang đã được thay thế bằng quy định hiện tại ở trên.


- [x] Kiểm tra toàn bộ mã nguồn chạy ứng dụng trong `frontend/src`, tách riêng các file kiểm thử.
- [x] Dữ liệu thiết bị, đơn thuê, dashboard, công nợ, thanh toán và chứng từ được lấy từ API. Không thấy bộ dữ liệu nghiệp vụ giả được import để chạy ứng dụng.
- [x] Dữ liệu nghiệp vụ lưu ở ba PostgreSQL qua backend; cấu hình volume nằm trong `docker-compose.yml`.
- [x] Phát hiện JWT từng lưu trong `sessionStorage`; đã thay bằng biến trong bộ nhớ của trang ở `session.ts`.
- [x] Khi mở bản mới, chỉ xóa khóa `token` cũ trong `sessionStorage`; không đọc hoặc khôi phục token cũ.
- [x] Mã ứng dụng không ghi dữ liệu vào localStorage/sessionStorage, IndexedDB, cookie hoặc Cache API; không đăng ký service worker.
- [x] Các request fetch dữ liệu, tải chứng từ và xem bằng chứng dùng `cache: 'no-store'`. Nginx trả `Cache-Control: no-store`, đã kiểm tra trên login, thông tin tài khoản và danh mục thiết bị thật.
- [x] Dữ liệu mẫu và Axios/fetch mock trong `*.test.*` chỉ phục vụ unit test, không được import vào luồng chạy ứng dụng.
- [x] Thông tin tài khoản admin demo nằm trong `.secrets/demo-account.json` ở máy chạy dự án, không thuộc frontend. Tài khoản và mật khẩu băm được lưu ở backend/database.

## Phạm vi của trạng thái tạm

React vẫn giữ dữ liệu cần hiển thị, nội dung form, giỏ thuê chưa gửi và token trong RAM của trang. Đây là trạng thái tạm để giao diện hoạt động, không phải nơi lưu bền vững hay nguồn dữ liệu chính thức. Backend xác thực quyền và quyết định kết quả nghiệp vụ; tổng tiền tại giỏ chỉ là tạm tính.

Khi tải lại hoặc đóng trang, token và giỏ thuê tạm mất; người dùng cần đăng nhập lại. Đơn thuê đã tạo trong PostgreSQL vẫn còn. Việc người dùng chủ động tải chứng từ là xuất file theo thao tác của họ. Kiểm tra này không kiểm soát chức năng lưu mật khẩu của trình duyệt, extension hay xóa các bản cache được tạo trước khi cập nhật.

## Bằng chứng

- `test-reports/65.md`: 21 test frontend đạt, gồm đăng nhập/đăng xuất không ghi storage, phiên trang mới không khôi phục token cũ, storage bị vô hiệu hóa; build Docker và kiểm tra/reload Nginx thành công.
- `test-reports/66.md`: đăng nhập thật, xác thực tài khoản, tuyến auth cũ và mới hoạt động; API auth/danh mục trả `no-store`.
- Quét mã chạy ứng dụng sau sửa chỉ còn `sessionStorage.removeItem('token')` phục vụ dọn token cũ.
