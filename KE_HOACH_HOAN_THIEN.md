# Checklist hoàn thiện hệ thống và triển khai web

> Cập nhật theo yêu cầu người dùng: đã xóa các tệp báo cáo và ngừng tạo báo cáo file. Các số báo cáo bên dưới chỉ là ghi chú lịch sử; kết quả kiểm thử mới chỉ in trong terminal.

Cập nhật: 2026-11-29.

File này theo dõi các công việc còn lại, dựa trên danh sách đã thống nhất trong chat. Tại thời điểm lập danh sách, hệ thống đã có bản chạy local, 75 test tự động đạt và 44 báo cáo kiểm thử. Những kết quả đó là nền tảng; không tự động chứng minh các hạng mục bên dưới đã hoàn thành.

## Đợt ổn định ứng dụng 2026-11-28 — đang thực hiện

- [x] Baseline: `.venv\Scripts\python infrastructure/scripts/verify_regression.py` — 12 phiên, 0 phiên lỗi; 74 test backend/policy/security + 44 frontend = 118 test đạt, 4 recovery và 9 migration checks đạt; build đạt. Chỉ dùng làm mốc trước sửa, không dùng để chứng minh tính năng mới.

Yêu cầu đầy đủ: infrastructure/requirements-stabilization.txt. Đây là phần theo dõi chính của đợt mới, giữ nguyên lịch sử phía dưới. Không tạo báo cáo Markdown riêng; kết quả chạy in terminal. Không sửa thuật toán Payment Service; các mục 2 và 5 cùng công việc liên quan giữ tạm hoãn đến đợt cuối.

- [x] Nhóm sửa lỗi A/B đầu tiên: lưu ID/payload phục hồi theo tài khoản, chống đổi payload khi chưa rõ kết quả; HTTP 401 tập trung/403 giữ phiên/late-401 không làm mất phiên mới; báo giá batch có chữ ký và kiểm tra giá dưới khóa trước phân bổ; lịch được gửi với +07:00. Lệnh: `npm --prefix frontend test` 55/55 đạt (có kiểm thử mới), `npm --prefix frontend run build` đạt; pytest integration test_equipment + test_categories + test_cart_quotes 21/21 đạt. Test cũ đã đổi mock HTTP theo hợp đồng báo giá mới, không giảm yêu cầu nghiệp vụ. 2 test UI lỗi do chờ nhãn nút trước khi refresh xong đã sửa sang chờ trạng thái ổn định và chạy lại đạt.
- [x] Test business-time chạy riêng ở Asia/Ho_Chi_Minh, UTC, Asia/Tokyo, America/New_York, Europe/London: 1/1 mỗi môi trường, gồm mốc DST và chuyển ngày UTC. Đây là 1 case chạy 5 môi trường, không cộng thành 5 case khác nhau.
- [x] 2026-11-29: thêm API/UI khách hàng chỉ đọc, phân trang server mặc định 20/cap 100, lịch sử và chẩn đoán Saga; kho ảnh bền vững/upload kiểm tra nội dung, giữ nguyên ảnh cũ. 8 test mới (7 Rental integration + 1 Equipment pagination) đạt; dataset 215 dòng, aggregate, quyền sở hữu và ảnh được kiểm chứng. Migration replay/drift: 9/9 đạt. Frontend sau phân trang: 57/57 đạt; build đạt.
- [x] 2026-11-29: 2 test health/correlation đạt; metrics nội bộ yêu cầu service token, màn hình health yêu cầu ADMIN. 3 test snapshot encryption/tamper/traversal/refuse live restore đạt; đây chưa thay thế restore thực.
- [x] 2026-11-29: `check_production.py` đạt Compose/version/không publish backend-DB/TLS có xác minh certificate tự ký riêng/redirect HTTP/chặn internal route. Chỉ là smoke test cấu hình local, không phải server thật.
- [ ] Đang chạy browser mở rộng trên 4 viewport; desktop và laptop đã đạt 8/8 mỗi viewport trong lượt hiện tại, chưa chốt tổng cho đến khi toàn bộ chạy xong. Các lỗi harness đã phát hiện: chờ kết quả tìm kiếm, locator select và fixture quá hạn vi phạm end>start; đã sửa harness, không sửa quy tắc nghiệp vụ để làm test xanh.
- [ ] Công cụ backup/restore, log/rotation, cấu hình release và CI đã có mã; chưa tích tổng trước khi chạy kiểm chứng đầy đủ. Chưa chạy Actions trên GitHub, chưa triển khai server thật.
- [x] 2026-11-29: browser E2E thực 32/32 trên desktop/laptop/tablet/mobile, 8 kịch bản mỗi viewport. Hai kịch bản bổ sung quản trị kho/health/diagnostics và explicit resend đã đạt riêng desktop; đang đưa vào lượt cuối 40 case sau cập nhật.
- [x] 2026-11-29: `backup/rehearsal.py` khôi phục thành công project riêng echo-restore-506085f63a. Đối chiếu toàn bộ số dòng/revision ba DB, checksum archive và hash mọi file; tải lại ảnh sản phẩm tùy chỉnh và ảnh bằng chứng có quyền đúng; Saga BOOKING đang chờ phục hồi đúng một Item/reservation. RTO services-ready 58,08s; đến khi xác minh phục hồi nghiệp vụ 70,56s. Không ghi đè môi trường đang dùng. Các lần đầu phát hiện/sửa thiếu volume, test secret restore và network edge của Gateway; chưa tính các lần đó là đạt.
- [x] Giai đoạn 5 — công cụ backup/restore local: snapshot khi dừng ingress/writer/worker, mã hóa AES-GCM/key riêng, manifest/hash, retention chỉ sau verify, restore project mới và kiểm tra phục hồi thực. Đích offsite và lịch chạy trên server chưa được triển khai thực; RPO 24h vẫn là mục tiêu, không phải kết quả đã đo.
- [x] 2026-11-29: lượt hồi quy sau sửa harness đạt 14/14 phiên, 0 phiên lỗi; 93 backend/policy/security + 57 frontend = 150 case duy nhất lúc chạy, không cộng 12 case Equipment được lặp trong phiên workers. Workers: 15/15 (12 API cũ + 3 replay mới) với hai worker Rental/Equipment; worker phụ Rental loại PAYMENT/DEBT/CANCEL và financial housekeeping. Recovery 4/4, migration 9/9; build đạt. Lần trước thất bại do dùng chung account có công nợ giữa các bài mới và stdout Windows cp1252; đã tách account, không xóa công nợ, cấu hình UTF-8 và chạy lại đạt.
- [x] 2026-11-29: đo tải 10/25/50/100 VU, lượt đầu 185 intent/185 order duy nhất, 0 overlap và 0 intent chưa kết thúc; 0 lỗi/timeout ở cả 4 mức. P95 lần lượt 187 / 1719 / 5484 / 14235 ms. Login đang giữ connection trong lúc Argon2; đã đưa đọc account ra giao dịch ngắn, giới hạn hash jobs=4, giữ tham số hash. Lượt đo lại đủ bốn mức cũng đạt đối chiếu 185/185; ở 100 VU RPS 21,10→34,87, P95 14235→11203 ms, mean 5969,59→2693,38 ms. Đây là burst có đăng nhập, chưa phải cam kết 100 người dùng đáp ứng nhanh trên server thật. Sẽ chạy hồi quy cuối sau tối ưu auth.
- [x] 2026-11-29: thêm timing SQL không lưu query/parameters, cap/window 10.000 mẫu/5 phút; 14 test infra/observability sau tối ưu auth đạt. Snapshot tests mở rộng: 5/5 đạt, gồm retention không xóa backup project khác/legacy/partial và từ chối chính sách xóa sạch. File .erbackup chỉ được công bố sau verify, tên có project và microseconds; 2 case retention mới chưa nằm trong con số 150 của lượt trước.
- [ ] Phần nghiệm thu mở rộng của A/B: browser với mất response/hết phiên giữa thao tác; hồi quy cuối toàn bộ/restart/handover-return sau các thay đổi mới. Chưa dùng baseline cũ để tích mục này.
- [ ] Giai đoạn 1: baseline; ID thao tác ổn định/phục hồi; giỏ cập nhật từ backend và bảo vệ báo giá; giờ Việt Nam thống nhất.
- [ ] Giai đoạn 2: HTTP 401 tập trung, 403 không đăng xuất, phục hồi thao tác theo tài khoản không tự gửi lại.
- [ ] Giai đoạn 3: khách hàng; phân trang/tìm/lọc; chi tiết Saga; ảnh và các thao tác quản trị thuộc phạm vi.
- [ ] Giai đoạn 4: browser E2E thực trên môi trường riêng, desktop/laptop/tablet/mobile và tình huống lỗi.
- [x] Giai đoạn 5: backup nhất quán DB/ảnh, checksum/retention/mã hóa; restore riêng và đối chiếu dữ liệu đã đạt như bằng chứng phía trên.
- [ ] Giai đoạn 6: log/correlation/rotation, health/worker/cảnh báo, đo tải và kiểm thử hai worker.
- [ ] Giai đoạn 7: production riêng, chuẩn bị Linux/server, CI, version/release/migration/rollback.
- [ ] Giai đoạn 8: đồng bộ tài liệu, hồi quy cuối, phân loại đã đạt/chưa nghiệm thu/chưa làm/bị chặn/tạm hoãn.
- [ ] Triển khai server thực: chưa có thông tin server/domain, không mua hay chuyển dữ liệu tự động; tiếp tục các việc độc lập.

## Rà soát hiện trạng ngày 2026-11-28

Phạm vi: rà mã nguồn và các phần cần hoàn thiện trước bàn giao; không triển khai tính năng mới trong lượt rà này. Kết quả mới: 44 test frontend, 20 test policy/security đạt; kiểm tra Gateway danh mục/tìm kiếm, bộ seed 35/96 và 35 ảnh SVG đạt. Không tạo báo cáo file. Các dòng số báo cáo cũ chỉ là lịch sử, không phải tài liệu đang còn lưu.

### Cần sửa hoặc hoàn thiện ở ứng dụng

- [ ] Ưu tiên 1 — Giữ operation_id và payload cho cùng một ý định thao tác khi mất phản hồi/nhấn thử lại. Hiện catalog.tsx book và rentals.tsx submit tạo ID mới mỗi lần bấm. Backend chỉ nhận diện trùng theo cùng operation_id; vì vậy còn nguy cơ tạo đơn mới nếu request đầu đã được nhận nhưng response bị mất. Đây là phát hiện từ mã, chưa tái hiện lỗi mất response trong lượt rà này.
- [ ] Ưu tiên 2 — Làm mới giá/thông tin/trạng thái sản phẩm từ API khi mở giỏ đã lưu và trước khi xác nhận. Hiện tổng tạm tính dùng daily_rate trong snapshot localStorage, chỉ khả dụng được đọc lại; thay đổi giá trên admin có thể chưa phản ánh ở giỏ. Backend vẫn tính giá chính thức từ dữ liệu của mình.
- [ ] Ưu tiên 3 — Chuẩn hóa thời gian chọn theo Asia/Ho_Chi_Minh thay vì dựa vào new Date(value) của trình duyệt. Hiện backend dùng giờ Việt Nam nhưng FE chuyển chuỗi không múi giờ bằng múi giờ máy, cần kiểm tra/sửa trường hợp khách ở múi giờ khác.
- [ ] Hoàn thiện xử lý 401/403 trong lúc đang thao tác. Bản hiện tại đã sửa khôi phục phiên khi mở trang; API fetch chung vẫn chỉ ném lỗi, chưa có luồng thống nhất đưa về đăng nhập rồi trở lại thao tác.
- [ ] Bổ sung quản lý khách hàng trong Rental Service và ADMIN: danh sách, tìm kiếm, xem đơn/công nợ theo khách. Có trong yêu cầu gốc, hiện chưa thấy API/màn hình riêng.
- [ ] Phân trang và tìm/lọc danh sách đơn, thiết bị vật lý, công nợ. Danh mục/sản phẩm có tìm/lọc; GET rentals hiện giới hạn 200 đơn, admin operations giới hạn 200 dòng, chưa có phân trang để xem phần cũ hơn.
- [ ] Màn hình chi tiết thao tác đang xử lý/lỗi: số lần retry, thời điểm thử tiếp, bước đang chạy, lý do và tên thao tác dễ hiểu. Backend có một phần thông tin, dashboard hiện mới là bảng gần đây.

### Cần kiểm chứng thêm

- [ ] Browser E2E toàn bộ luồng thực tế sau thay đổi giao diện: giỏ/lịch, tạo đơn, gia hạn, hủy, quản lý kho, thay thiết bị, bàn giao, trả hỏng/mất và ảnh bằng chứng; desktop lẫn điện thoại. Unit/component tests và các API/Saga tests trước đó không thay thế việc này.
- [ ] Bấm lặp, mất phản hồi sau khi backend đã nhận, tải lại giữa thao tác, hết phiên giữa chừng và thay đổi kho/giá/danh mục khi giỏ đang được giữ.
- [ ] Đo tải định lượng (response time, tỷ lệ lỗi, CPU/RAM/kết nối DB). Các kiểm tra tranh chấp nghiệp vụ nhỏ trước đây chưa cho biết sức tải thực tế.

### Còn thiếu cho vận hành và bàn giao

- [ ] Script backup tự động các database và kho ảnh bằng chứng; khôi phục thử sang môi trường riêng. Hiện chủ yếu có volume và hướng dẫn, chưa thấy script/quy trình restore được nghiệm thu.
- [ ] Cấu hình production/server/tên miền/HTTPS, kiểm tra truy cập từ mạng khác và reboot; môi trường hiện tại vẫn là local.
- [ ] Giám sát và log vận hành: mã thao tác để tra lỗi, log rotation, dung lượng đĩa, công việc treo và cảnh báo. Healthcheck đã có nhưng chưa đủ.
- [ ] CI và quy trình release/rollback tương thích schema; chưa thấy cấu hình CI trong repo.
- [ ] Đồng bộ tài liệu/checklist với phiên bản hiện tại; tài liệu implementation-status còn mang cổng 8090 và số test của bản cũ. Không dùng các checkbox lịch sử để suy ra chưa có tính năng đã triển khai.

## Cách cập nhật

- `[ ]`: chưa hoàn thành hoặc chưa đủ bằng chứng kiểm chứng.
- `[x]`: đã thực hiện và kiểm chứng đạt trong đúng phạm vi công việc.
- Tích từng công việc con ngay khi đạt; chỉ tích mục tổng khi tất cả công việc con và điều kiện hoàn thành đều đạt.
- Nếu bị chặn, giữ `[ ]` và ghi rõ nguyên nhân, thông tin cần bổ sung ở phần ghi chú của mục đó.
- Không thay đổi kết quả báo cáo cũ. Nếu có lỗi mới làm mất điều kiện đã đạt, bỏ tích mục liên quan và ghi lý do.
- Khi hoàn thành, ghi ngày và bằng chứng; không tích chỉ vì đã viết code hoặc build thành công.

Thứ tự dự kiến: **1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12**. Thông tin VNPAY ở mục 5 có thể chuẩn bị song song. Việc chưa có credentials không chặn những phần độc lập.

## 1. Idempotency và phục hồi lỗi mạng

- [ ] Hoàn thành mục 1.
- [ ] Rà soát cách tạo, lưu và tái sử dụng `operation_id` trên frontend và backend.
- [ ] Giữ nguyên ID khi thử lại cùng một thao tác sau lỗi mạng; chỉ tạo ID mới cho ý định nghiệp vụ mới.
- [ ] Kiểm thử tạo đơn và gia hạn khi service đã xử lý nhưng phản hồi bị mất.
- [ ] Kiểm thử bàn giao và trả thiết bị khi phản hồi bị mất hoặc service restart giữa thao tác.
- [ ] Kiểm thử hủy đơn khi thao tác liên quan đang chờ đối soát.
- [ ] Xác minh không phát sinh đơn, phiên thanh toán, công nợ hoặc biên bản trùng.
- [ ] Lưu báo cáo kiểm thử và cập nhật tài liệu liên quan.

**Điều kiện hoàn thành:** thử lại và recovery giữ đúng kết quả nghiệp vụ, không tạo dữ liệu trùng hoặc quyết định thất bại chỉ dựa trên timeout.

**Ghi chú/bằng chứng:** Chưa xử lý trong checklist này. Các điểm cần sửa phải được phân biệt với trường hợp mới cần kiểm thử thêm.

## 2. Đối soát thanh toán và hoàn tiền

- [ ] Hoàn thành mục 2.
- [ ] Rà soát liên kết giữa payment, giao dịch gateway và từng yêu cầu refund.
- [ ] Xác minh kết quả đối soát được áp dụng cho đúng giao dịch/yêu cầu hoàn tiền.
- [ ] Bổ sung lịch retry và thông tin lần xử lý tiếp theo cho từng công việc khi cần.
- [ ] Kiểm thử công việc cũ bị treo không ngăn công việc mới được xử lý.
- [ ] Hoàn thiện trạng thái kết thúc cho giao dịch thất bại/hết hạn theo kết quả xác minh.
- [ ] Bổ sung nhận diện và cảnh báo giao dịch cần đối soát.
- [ ] Kiểm thử callback trùng, thu tiền thừa, refund timeout và phục hồi sau restart.
- [ ] Lưu báo cáo kiểm thử và mô tả cách xử lý trường hợp chưa xác định được kết quả.

**Điều kiện hoàn thành:** từng khoản thu/hoàn tiền truy được nguồn gốc và trạng thái; kết quả chưa rõ được giữ để đối soát, không tự coi là thành công. Nghiệm thu gateway thật được theo dõi riêng ở mục 5.

**Ghi chú/bằng chứng:** Chưa xử lý trong checklist này.

## 3. Màn hình và thao tác còn thiếu

- [ ] Hoàn thành mục 3.
- [ ] Đối chiếu toàn bộ màn hình CUSTOMER/ADMIN với phạm vi yêu cầu ban đầu.
- [ ] Bổ sung API và màn hình danh sách/tìm kiếm khách hàng cơ bản.
- [ ] Cho phép ADMIN xem đơn thuê và công nợ theo khách hàng.
- [ ] Hoàn thiện phân trang, tìm kiếm và lọc các danh sách cần thiết.
- [ ] Hiển thị chi tiết thao tác đang lỗi, trạng thái retry và thông tin phù hợp với từng vai trò.
- [ ] Cho khách tiếp tục phiên thanh toán công nợ đang hoạt động khi phiên còn hợp lệ.
- [ ] Kiểm tra phân quyền, quyền sở hữu và việc không lộ mã/UUID thiết bị vật lý cho CUSTOMER.
- [ ] Kiểm thử giao diện/API liên quan và lưu báo cáo mới.

**Điều kiện hoàn thành:** CUSTOMER và ADMIN thực hiện được các nghiệp vụ thuộc phạm vi trên giao diện, không cần gọi API thủ công. Không bổ sung chat, khuyến mại, đánh giá hoặc chức năng ngoài phạm vi ban đầu.

**Ghi chú/bằng chứng:** Chưa xử lý trong checklist này.

## 4. Kiểm thử toàn bộ quy trình trên trình duyệt

- [ ] Hoàn thành mục 4.
- [x] Kiểm thử đăng ký, đăng nhập, đăng xuất và route guard. Hoàn thành 2026-11-27: 14 test frontend ở 48.md và browser với API thật ở 50.md; trang auth riêng, chỉ hiện shell sau đăng nhập.
- [ ] Kiểm thử chọn thiết bị, lịch thuê, giỏ và tạo đơn.
- [ ] Kiểm thử gia hạn, hủy và hiển thị trạng thái hoàn tiền.
- [ ] Kiểm thử ADMIN quản lý thiết bị, bàn giao, thay thế và điều chỉnh hạn trả.
- [ ] Kiểm thử trả toàn bộ, hỏng/mất, upload và truy cập ảnh bằng chứng.
- [ ] Kiểm thử công nợ, tiếp tục thanh toán và tải PDF.
- [ ] Kiểm thử nhập sai, mất mạng, bấm lặp và không đủ quyền.
- [ ] Kiểm tra các luồng chính trên desktop và điện thoại.
- [ ] Lưu bằng chứng và báo cáo, ghi rõ bước nào dùng IPN mô phỏng.

**Điều kiện hoàn thành:** từng luồng CUSTOMER/ADMIN có kết quả browser E2E trong môi trường đã nêu. Giao dịch VNPAY Sandbox thật phải có bằng chứng riêng ở mục 5; API tests không thay thế browser E2E.

**Ghi chú/bằng chứng:** Đã có kiểm tra browser một phần ở các báo cáo trước; chưa đủ để tích mục này.

## 5. Nghiệm thu VNPAY Sandbox thật

- [ ] Hoàn thành mục 5.
- [ ] Có tài khoản merchant Sandbox và cấu hình `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` trong môi trường cục bộ/server phù hợp.
- [ ] Có URL IPN HTTPS công khai và Return URL được cấu hình đúng.
- [ ] Thực hiện giao dịch Sandbox thật cho tiền thuê.
- [ ] Thực hiện giao dịch Sandbox thật cho gia hạn và công nợ gộp.
- [ ] Xác minh callback/đối soát, amount, merchant, trạng thái đơn và chứng từ.
- [ ] Kiểm chứng xử lý callback trùng và các kết quả không thành công phù hợp với Sandbox.
- [ ] Thực hiện hủy/hoàn tiền và đối soát kết quả thực tế với merchant theo khả năng được cấp.
- [ ] Lưu báo cáo và mã tham chiếu an toàn; không lưu secret, mật khẩu hoặc token vào báo cáo/Git.

**Điều kiện hoàn thành:** kết quả thu/hoàn tiền được xác minh và khớp dữ liệu merchant. Chỉ tạo URL, browser redirect hoặc callback mô phỏng không đủ để tích hoàn thành.

**Đang chặn:** chưa có credentials và IPN HTTPS công khai. Người dùng trước đó xác nhận tiếp tục các phần độc lập. Nếu Sandbox hạn chế hoàn tiền, ghi rõ phần chưa nghiệm thu và giữ công việc đó chưa tích.

## 6. Cấu hình production và bảo mật khi đưa lên web

- [ ] Hoàn thành mục 6.
- [ ] Tạo cấu hình production riêng, giữ cấu hình local sử dụng được.
- [ ] Cấu hình tên miền, HTTPS, proxy và các URL callback.
- [ ] Quản lý secrets và RSA keys riêng cho môi trường server, không đưa vào Git/image/log.
- [ ] Rà soát địa chỉ IP gửi VNPAY và cách nhận IP qua reverse proxy đáng tin cậy; xử lý giá trị `127.0.0.1` đang dùng trong gateway.
- [ ] Kiểm tra API nội bộ và database không bị công khai ra Internet.
- [ ] Kiểm tra phân quyền ảnh bằng chứng, JWT và giới hạn request/rate limit ở môi trường public.
- [ ] Kiểm tra cấu hình thực tế và lưu báo cáo triển khai/bảo mật.

**Điều kiện hoàn thành:** truy cập qua HTTPS, cấu hình các môi trường rõ ràng và không làm lộ database, API nội bộ hoặc secrets.

**Ghi chú/bằng chứng:** Chưa chọn tên miền/server và chưa triển khai production.

## 7. Triển khai lên server

- [ ] Hoàn thành mục 7.
- [ ] Chốt server và tên miền sử dụng.
- [ ] Cài Docker Engine/Compose và chuẩn bị thư mục triển khai.
- [ ] Đưa mã nguồn/image lên server và tạo cấu hình/secrets riêng.
- [ ] Chạy migration và khởi động đúng ba business service cùng hạ tầng.
- [ ] Chốt có chuyển dữ liệu local hay dùng dữ liệu mới; không tự reset/ghi đè dữ liệu.
- [ ] Kiểm tra truy cập từ thiết bị/mạng khác.
- [ ] Kiểm tra ứng dụng tiếp tục chạy khi máy cá nhân tắt và phục hồi sau reboot server.
- [ ] Lưu báo cáo deployment và thông tin vận hành không chứa bí mật.

**Điều kiện hoàn thành:** website hoạt động trên server độc lập với máy cá nhân, các service/database healthy và dữ liệu được giữ đúng.

**Phụ thuộc:** mục 6; cần thông tin server/tên miền khi bắt đầu.

## 8. Backup và khôi phục

- [ ] Hoàn thành mục 8.
- [ ] Viết script backup ba database.
- [ ] Backup private evidence volume cùng metadata liên quan.
- [ ] Lưu bản sao ngoài server chạy ứng dụng.
- [ ] Chốt lịch chạy, thời gian giữ bản sao và mức mất dữ liệu/thời gian khôi phục chấp nhận được.
- [ ] Theo dõi kết quả backup và phát hiện backup thất bại.
- [ ] Khôi phục thử vào môi trường riêng, không ghi đè dữ liệu đang vận hành.
- [ ] Đối chiếu đơn, giao dịch, chứng từ và ảnh sau khôi phục; lưu báo cáo.

**Điều kiện hoàn thành:** có bản backup sử dụng được và bằng chứng restore thành công. Volume Docker trên cùng server chưa thay thế backup.

**Ghi chú/bằng chứng:** Hiện có volume lưu dữ liệu; chưa có quy trình backup/restore được nghiệm thu.

## 9. Theo dõi vận hành

- [ ] Hoàn thành mục 9.
- [ ] Bổ sung log có operation ID và thông tin lỗi đủ để điều tra, không chứa bí mật.
- [ ] Cấu hình xoay vòng/giới hạn dung lượng log.
- [ ] Theo dõi health service, database và dung lượng ổ đĩa.
- [ ] Theo dõi Saga/payment/refund bị treo hoặc retry kéo dài.
- [ ] Bổ sung thông tin vận hành cần thiết trên màn hình ADMIN.
- [ ] Cấu hình cách cảnh báo phù hợp và kiểm thử tình huống lỗi thực tế.
- [ ] Lưu hướng dẫn xử lý sự cố và báo cáo kiểm thử.

**Điều kiện hoàn thành:** phát hiện được service lỗi, giao dịch treo và ổ đĩa gần đầy; quản trị viên có đủ thông tin để xử lý.

**Ghi chú/bằng chứng:** Healthcheck và màn hình operation cơ bản đã có; chưa đủ để tích mục vận hành hoàn chỉnh.

## 10. Đo tải và điều chỉnh tài nguyên

- [ ] Hoàn thành mục 10.
- [ ] Xác định các kịch bản và mức tải cần phục vụ.
- [ ] Viết bài kiểm thử nhiều khách xem danh mục, xem khả dụng và tạo đơn.
- [ ] Kiểm thử tranh thiết bị đồng thời dưới tải và kiểm tra tính đúng của dữ liệu.
- [ ] Đo thời gian phản hồi, tỷ lệ lỗi, CPU/RAM và số kết nối PostgreSQL.
- [ ] Điều chỉnh giới hạn tài nguyên, worker và connection pool dựa trên số liệu.
- [ ] Chạy lại sau điều chỉnh và lưu báo cáo so sánh.
- [ ] Ghi rõ tải đã đo được và giới hạn của môi trường đo.

**Điều kiện hoàn thành:** có số liệu thực tế về sức tải; không suy diễn concurrency test nhỏ hoặc Docker healthy thành số người dùng hệ thống chịu được.

**Ghi chú/bằng chứng:** Đã có kiểm thử tranh chấp nghiệp vụ; chưa có load test định lượng.

## 11. Cập nhật phiên bản và kiểm thử tự động

- [ ] Hoàn thành mục 11.
- [ ] Thêm CI chạy các kiểm thử/build phù hợp và lưu kết quả.
- [ ] Quản lý phiên bản image và cấu hình triển khai để tái lập được.
- [ ] Tách/kiểm soát bước chạy migration khi cập nhật hoặc tăng số replica.
- [ ] Rà soát worker khi tăng replica, kiểm chứng không xử lý trùng.
- [ ] Viết quy trình cập nhật và quay lại phiên bản ứng dụng trước khi có lỗi.
- [ ] Kiểm chứng tương thích schema khi rollback ứng dụng; không tự downgrade/xóa DB.
- [ ] Xử lý các cách dùng thư viện đang có cảnh báo deprecation trong phạm vi cần thiết.
- [ ] Chạy thử quy trình và lưu báo cáo.

**Điều kiện hoàn thành:** có thể cập nhật theo quy trình đã kiểm chứng, bảo toàn dữ liệu và có cách phục hồi khi bản mới lỗi.

**Ghi chú/bằng chứng:** Đã có runner regression cục bộ; chưa có CI/CD và quy trình release được nghiệm thu.

## 12. Tài liệu và nghiệm thu cuối

- [ ] Hoàn thành mục 12.
- [ ] Cập nhật kiến trúc, sơ đồ database và tài liệu API theo mã nguồn cuối.
- [ ] Đối chiếu các bảng đang hợp nhất với yêu cầu ban đầu và cách trình bày/nghiệm thu đồ án.
- [ ] Cập nhật hướng dẫn chạy local, production, secrets, backup, cập nhật và xử lý sự cố.
- [ ] Hoàn thiện kịch bản demo CUSTOMER/ADMIN và dữ liệu demo phù hợp.
- [ ] Chạy regression cuối trên phiên bản được bàn giao.
- [ ] Kiểm thử trên server, gồm các điều kiện nghiệm thu VNPAY thực tế ở mục 5.
- [ ] Kiểm tra mục lục, số thứ tự, nội dung và việc loại bí mật khỏi báo cáo kiểm thử.
- [ ] Lập danh sách rõ phần đạt, chưa đạt, giới hạn môi trường và việc cần bàn giao tiếp.
- [ ] Cập nhật toàn bộ checkbox và bằng chứng trong file này theo kết quả thực tế.

**Điều kiện hoàn thành:** mã nguồn, cấu hình triển khai, tài liệu, bản chạy và báo cáo khớp nhau. Chỉ tuyên bố hoàn thành toàn bộ khi đủ điều kiện nghiệm thu của yêu cầu gốc.

**Ghi chú/bằng chứng:** Đã có tài liệu nền tảng; phải cập nhật theo các thay đổi ở mục 1–11.

## Bổ sung: quản lý danh mục sản phẩm

- [x] Migration 0004: bảng equipment_categories, category_id FK, brand/specifications; bảo toàn sản phẩm/unit/lịch/snapshot cũ (83.md, 86.md, 91.md).
- [x] API ADMIN tạo/sửa/tìm/ngừng/kích hoạt lại và đếm sản phẩm; không xóa vật lý (88.md).
- [x] ADMIN chọn/lọc danh mục trong màn hình sản phẩm; CUSTOMER kết hợp danh mục/tìm kiếm và xem khả dụng theo lịch (94.md, 104.md).
- [x] Chặn đơn mới theo trạng thái danh mục, duy trì cam kết và các luồng Saga cũ (88.md, 100.md).
- [x] Seed 8 danh mục, 35 sản phẩm, 96 unit; 35 ảnh SVG, metadata và giá/bồi thường mô phỏng (90.md, 92.md, 95.md).
- [x] Seed lặp không trùng, không ghi đè giá/tình trạng đã sửa (90.md, 93.md).
- [x] Giữ đúng ba business service/database; service ports 8001/8002/8003, Gateway container 80, Vite 5173; frontend qua Gateway (89.md, 97.md, 103.md).
- [ ] Bind Gateway ra cổng host 80 trên máy hiện tại: bị chiếm bởi tiến trình hiện có; đã dùng APP_PORT=8001 để bản chạy hoạt động. `.env.example` giữ mặc định 80. Bằng chứng lỗi: 85.md; bản chạy khôi phục: 89.md.
- [x] Tài liệu triển khai, API/schema và ma trận 20 mục kiểm tra: docs/CATEGORY_MANAGEMENT.md. Không đánh dấu hoàn thành các mục tổng ngoài phạm vi.

## Nhật ký cập nhật checklist

- [x] 2026-11-28: điều hướng theo vai trò khi đăng nhập/khôi phục phiên. ADMIN mở / hoặc /cart sẽ về /admin, bỏ qua đường dẫn khách đã nhớ; chỉ tiếp tục các trang quản trị hợp lệ. 44 test frontend đạt, không tạo báo cáo file.

- [x] 2026-11-28: thay datetime-local bằng chọn ngày + danh sách giờ 08:00–21:30 chỉ có phút 00/30 (giỏ thuê, gia hạn, điều chỉnh khi bàn giao). Giữ note dưới lịch, chuyển lỗi nghiệp vụ khỏi cạnh nút thuê, bỏ số lượng còn khỏi giỏ và chỉ hiển thị ở danh sách sản phẩm theo lịch đã chọn. 40 test frontend đạt; không tạo báo cáo file.

- [x] 2026-11-28: chờ khôi phục giỏ/lịch theo tài khoản trước khi render màn hình, tránh ghi đè lịch đã lưu; kiểm tra chuyển đơn thuê/công nợ/chứng từ, tải lại trang và khôi phục bộ lọc. 35 test frontend đạt; không tạo báo cáo file.

- [x] Khôi phục lưu trạng thái frontend theo yêu cầu mới: giỏ nháp/số lượng/lịch/bộ lọc theo tài khoản, ghi nhớ trang, giữ token khi lỗi mạng/5xx và quay lại trang đang làm sau đăng nhập lại. 34 test frontend đạt, không tạo báo cáo file.

- [x] Chuyển chọn ngày nhận/trả và kiểm tra khả dụng về giỏ thuê, bỏ khỏi danh mục sản phẩm. 29 test frontend đạt; không tạo báo cáo file theo yêu cầu hiện tại.

- [x] Triển khai yêu cầu quản lý danh mục đầy đủ ở mức ứng dụng: bảng chuẩn hóa/FK, API, UI theo vai trò, bộ seed 35/96, hồi quy và tài liệu. Báo cáo mới 81–105; frontend 28 test (104.md), backend/security 74 test theo các phiên trong docs/CATEGORY_MANAGEMENT.md, 6 Saga cuối đều đạt (105.md). Riêng bind Gateway host 80 vẫn chưa đạt do cổng bị chiếm; local giữ 8001, không thay thế hay xóa dữ liệu cũ.

- [x] Rút gọn cả giao diện user/admin: logo chỉ icon + Echo Rent, bỏ banner/khẩu hiệu/nhãn trang phụ và footer; căn giữa icon tìm kiếm. Thêm danh mục sản phẩm lưu PostgreSQL qua migration 0003, admin sửa danh mục trong form và user lọc theo danh mục + từ khóa, có Xem tất cả. Bằng chứng: 73.md (build/migrate), 75.md (24 test frontend), 77.md (13 test API thiết bị), 79.md (deploy cuối), 80.md (danh mục API thật); 76.md và 78.md giữ nguyên để ghi nhận lỗi kiểm tra đã khắc phục.

- [x] Đồng bộ tên thương hiệu chính xác “Echo Rent” ở logo đăng nhập/đăng ký, thanh bên admin/khách hàng, footer và tiêu đề tab trình duyệt. Bằng chứng: test-reports/72.md (build/deploy thành công).

- [x] Rút gọn trang admin: bỏ khẩu hiệu/giờ mở cửa, dòng giới thiệu phía trên và dưới tiêu đề, thanh quảng bá/giỏ thuê và footer khách hàng; menu theo vai trò, admin chỉ có chức năng quản trị (gồm quản lý đơn/công nợ/chứng từ), giữ Đăng xuất cố định. Bằng chứng: test-reports/70.md (23 test/build/deploy), 71.md (kiểm tra menu và text sau sửa).

- [x] Theo đính chính của người dùng: cho phép sessionStorage lưu JWT để giữ phiên trong tab; dữ liệu nghiệp vụ vẫn ở backend. Cố định vùng tài khoản/nút Đăng xuất, cho menu admin cuộn riêng. Bằng chứng: test-reports/67.md, 68.md (build/deploy), 69.md (23 test). Thay thế yêu cầu token chỉ ở RAM trong lần kiểm tra trước.

- [x] Kiểm tra dữ liệu frontend, bỏ JWT trong sessionStorage, giữ phiên trong RAM và tắt lưu cache phản hồi. Bằng chứng: docs/FRONTEND_DATA_AUDIT.md; test-reports/65.md (21 test/build/deploy), 66.md (API thật và no-store). Hoàn thành phần kiểm tra này, chưa tích các mục tổng ngoài phạm vi.

- [x] Đổi API auth frontend sang Axios với URL tương đối `/api/auth/...`, cấu hình Nginx và cập nhật bản chạy cổng 8001. Bằng chứng: test-reports/62.md, 63.md (18 test, build/deploy), 64.md (đăng nhập và xác thực phiên qua gateway thật).

| Ngày | Nội dung | Bằng chứng |
|---|---|---|
| 2026-11-27 | Tạo checklist 12 mục; chưa tích các công việc còn lại | Danh sách việc đã thống nhất trong chat; lịch sử kiểm thử tại test-reports/README.md |
| 2026-11-27 | Hoàn thành phần kiểm thử đăng ký/đăng nhập/đăng xuất/route guard trong mục 4; đổi giao diện auth riêng sang cổng 8001 theo yêu cầu bổ sung | test-reports/48.md, 49.md, 50.md; các mục tổng 3 và 4 vẫn chưa tích vì còn nghiệp vụ khác |
| 2026-11-27 | Rút gọn auth theo ảnh mới: một card, hai tab, bỏ text phụ; xác nhận mật khẩu khi đăng ký | test-reports/52.md (15 test), 53.md (build/start), 54.md (browser); không tích hoàn thành các mục tổng ngoài phạm vi |
| 2026-11-27 | Sửa theo đính chính: giữ phong cách xanh/form cũ, chỉ bỏ chữ thừa; bỏ thiết kế tím, tabs và trường xác nhận mới thêm | test-reports/55.md (14 test), 56.md (build/start), 57.md (browser); thay thế hướng thiết kế của dòng trước |
| 2026-11-27 | Gom logo/form vào một khung chữ nhật, logo echo rent, thêm “chưa có tài khoản ?” dưới cùng | test-reports/58.md, 59.md, 60.md; hoàn thành thay đổi giao diện bổ sung |
