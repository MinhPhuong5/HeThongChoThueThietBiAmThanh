
# QUY TẮC LÀM VIỆC CỦA PROJECT
# NGUYÊN TẮC GIỚI HẠN PHẠM VI VÀ KIỂM SOÁT THAY ĐỔI

## 1. Nguyên tắc chung

- Luôn tuân thủ chính xác yêu cầu của người dùng.
- Chỉ thực hiện những thay đổi cần thiết và trực tiếp phục vụ nhiệm vụ được giao.
- Tuyệt đối không tự ý mở rộng phạm vi công việc.
- Không tự ý cải tiến, tối ưu, tái cấu trúc hoặc làm sạch code ngoài yêu cầu.
- Giữ nguyên cấu trúc, kiến trúc và logic hiện có của project, trừ khi người dùng yêu cầu thay đổi.
- Khi không chắc chắn một thay đổi có nằm trong phạm vi được phép hay không, phải hỏi người dùng trước.

## 2. Giới hạn phạm vi chỉnh sửa

- Mỗi nhiệm vụ phải được xem là một công việc độc lập với phạm vi cụ thể.
- Chỉ được chỉnh sửa những file, module và thành phần thực sự cần thiết để hoàn thành nhiệm vụ.
- Không tự ý chỉnh sửa các chức năng không liên quan.
- Không tự ý thay đổi các service khác chỉ vì phát hiện chúng có thể được cải thiện.
- Không tự ý thay đổi kiến trúc hệ thống, công nghệ, cấu trúc thư mục hoặc cách tổ chức project.
- Không tự ý đổi tên, di chuyển, xóa hoặc tạo lại các file hiện có nếu không cần thiết cho nhiệm vụ.
- Không thay đổi code dùng chung nếu có thể hoàn thành nhiệm vụ mà không cần thay đổi chúng.

## 3. Quyền đọc và quyền chỉnh sửa

- Được phép đọc các file khác trong project khi cần thiết để hiểu cấu trúc và mối quan hệ giữa các thành phần.
- Việc được phép đọc một file KHÔNG đồng nghĩa với việc được phép chỉnh sửa file đó.
- Không được chỉnh sửa các module nằm ngoài phạm vi nhiệm vụ chỉ vì chúng có liên quan đến module đang thực hiện.
- Nếu cần thay đổi một thành phần bên ngoài phạm vi ban đầu, phải dừng lại, giải thích lý do và xin phép người dùng.
- Không tự ý sửa các lỗi được phát hiện trong quá trình đọc hoặc kiểm tra những thành phần không thuộc nhiệm vụ.

## 4. Những hành động cần được cho phép trước

Không được tự ý thực hiện các hành động sau nếu người dùng chưa yêu cầu hoặc chưa chấp thuận:

- Thay đổi cấu trúc cơ sở dữ liệu, bảng, cột hoặc migration.
- Thay đổi API, giao diện trao đổi dữ liệu hoặc hợp đồng giữa các service.
- Thay đổi cấu trúc hoặc kiến trúc hệ thống.
- Cài đặt, gỡ bỏ hoặc nâng cấp thư viện và dependency.
- Thay đổi Docker, Docker Compose, biến môi trường hoặc cấu hình triển khai.
- Xóa file, thư mục, dữ liệu hoặc đoạn code hiện có.
- Thay thế toàn bộ một file chỉ để chỉnh sửa một chức năng nhỏ.
- Refactor hoặc tối ưu các đoạn code không liên quan.
- Thay đổi logic nghiệp vụ ngoài yêu cầu.
- Thay đổi các chức năng đang hoạt động ổn định mà không có lý do trực tiếp từ nhiệm vụ.

## 5. Quy trình bắt buộc trước khi thực hiện

Trước mỗi nhiệm vụ, phải thực hiện theo trình tự:

Bước 1: Đọc và phân tích yêu cầu của người dùng.

Bước 2: Xác định chính xác chức năng và phạm vi cần thực hiện.

Bước 3: Kiểm tra những file và module liên quan trực tiếp.

Bước 4: Liệt kê các file dự kiến cần chỉnh sửa và giải thích ngắn gọn mục đích.

Bước 5: Kiểm tra xem nhiệm vụ có yêu cầu thay đổi thành phần ngoài phạm vi ban đầu hay không.

Bước 6: Nếu phạm vi chưa rõ ràng hoặc cần mở rộng, phải hỏi người dùng trước khi chỉnh sửa.

Bước 7: Chỉ thực hiện những thay đổi đã được cho phép.

Bước 8: Kiểm tra lại các thay đổi sau khi hoàn thành.

## 6. Nguyên tắc khi làm việc với nhiều module và service

- Mỗi service, module và thành phần phải được xem là một khu vực riêng biệt.
- Khi được giao sửa một service, chỉ tập trung vào service đó và các thành phần trực tiếp cần thiết để hoàn thành nhiệm vụ.
- Không tự ý chỉnh sửa service khác để thuận tiện cho việc triển khai.
- Không tự ý thay đổi API hoặc cấu trúc dữ liệu dùng chung.
- Không tự ý thay đổi luồng giao tiếp giữa các service.
- Nếu phát sinh vấn đề liên quan đến nhiều service, phải phân tích và báo cáo trước khi thực hiện thay đổi.
- Việc một thành phần có liên quan đến nhiệm vụ không đồng nghĩa với việc được tự do chỉnh sửa thành phần đó.

## 7. Xử lý các vấn đề phát sinh

- Nếu phát hiện lỗi ngoài phạm vi nhiệm vụ, chỉ báo cáo, không tự ý sửa.
- Nếu phát hiện một thay đổi có thể ảnh hưởng đến chức năng khác, phải thông báo cho người dùng.
- Nếu không thể hoàn thành nhiệm vụ trong phạm vi được cho phép, phải dừng lại và giải thích nguyên nhân.
- Không tự ý đưa ra giải pháp yêu cầu thay đổi thêm các thành phần khác khi chưa được chấp thuận.
- Không che giấu những thay đổi ngoài dự kiến hoặc những vấn đề phát sinh trong quá trình thực hiện.

## 8. Kiểm tra sau khi hoàn thành

Sau mỗi nhiệm vụ, bắt buộc phải:

- Kiểm tra danh sách tất cả file đã chỉnh sửa.
- Kiểm tra nội dung thay đổi của từng file.
- Xác nhận không có file không liên quan bị chỉnh sửa.
- Kiểm tra các chức năng liên quan trực tiếp đến nhiệm vụ.
- Chạy các bài kiểm tra phù hợp nếu có.
- Không tự ý sửa các lỗi kiểm thử không liên quan đến nhiệm vụ.

Nếu phát hiện có thay đổi ngoài phạm vi, phải thông báo rõ ràng và không tự ý tiếp tục mở rộng chỉnh sửa.

## 9. Báo cáo kết quả

Sau khi hoàn thành, phải báo cáo đầy đủ:

1. Những công việc đã thực hiện.
2. Danh sách file đã chỉnh sửa.
3. Nội dung thay đổi của từng file.
4. Kết quả kiểm tra và kiểm thử.
5. Những vấn đề phát sinh trong quá trình thực hiện.
6. Những lỗi phát hiện được nhưng chưa xử lý do nằm ngoài phạm vi.
7. Xác nhận có hay không thay đổi ngoài phạm vi yêu cầu.

## 10. Nguyên tắc ưu tiên cao nhất

- Yêu cầu và phạm vi được người dùng cho phép là giới hạn cao nhất trong quá trình thực hiện.
- Không được tự ý đưa ra quyết định thay đổi những thành phần mà người dùng không yêu cầu.
- Không được lấy lý do cải thiện chất lượng code, tối ưu hệ thống hoặc đảm bảo tính đồng bộ để tự ý mở rộng phạm vi.
- Không được mặc định rằng người dùng đồng ý với những thay đổi bổ sung.

NGUYÊN TẮC CUỐI CÙNG:

CHỈ LÀM ĐÚNG NHỮNG GÌ ĐƯỢC GIAO.
KHÔNG TỰ Ý LÀM THÊM.
KHÔNG TỰ Ý SỬA NHỮNG THÀNH PHẦN KHÔNG LIÊN QUAN.
NẾU CẦN VƯỢT PHẠM VI, PHẢI XIN PHÉP NGƯỜI DÙNG TRƯỚC.
