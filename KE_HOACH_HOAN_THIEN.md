# Checklist hoàn thiện hệ thống và triển khai web

> Cập nhật theo yêu cầu người dùng: đã xóa các tệp báo cáo và ngừng tạo báo cáo file. Các nhiệm vụ cũ có chữ “lưu báo cáo” được hiểu là ghi kết quả terminal/checklist, không tạo lại tệp báo cáo. Các số báo cáo bên dưới chỉ là ghi chú lịch sử; kết quả kiểm thử mới chỉ in trong terminal.

Cập nhật: 2026-12-04.

## Tái cấu trúc Revenue — 03/12/2026

Phần này thay thế phạm vi thanh toán/gia hạn/công nợ/hoàn tiền trong các ghi chú lịch sử bên dưới.

- [x] Giai đoạn 1 — Rà soát toàn bộ Payment, gia hạn, các worker và dữ liệu cũ; không có đơn/Saga/giao dịch chính đang chờ cần tự chuyển trạng thái.
- [x] Giai đoạn 2 — Backup trước migration, chuyển sang revenue_db, giữ tám bảng Payment trong legacy_payment chỉ đọc; không xóa volume hay dữ liệu tài chính/gia hạn.
- [x] Giai đoạn 3 — Đặt thuê xác nhận ngay; hủy giải phóng lịch; bàn giao/trả phối hợp Equipment và lưu nghĩa vụ đồng bộ Revenue bền vững.
- [x] Giai đoạn 4 — Gỡ API/UI/worker thanh toán, gia hạn, công nợ, chứng từ và hoàn tiền khỏi luồng mới; mã hợp đồng cũ được lưu trong infrastructure/legacy.
- [x] Giai đoạn 5 — Ledger RENTAL/OVERDUE/COMPENSATION, báo cáo ngày/tháng/quý/năm, biểu đồ, top sản phẩm, lọc và Excel bảy sheet; bồi thường tách doanh thu cho thuê.
- [x] Giai đoạn 6 — Cập nhật UI ADMIN/CUSTOMER, Gateway/Compose/env/health/monitoring, backup/restore, CI và tài liệu API/kiến trúc/sequence/demo.
- [x] Giai đoạn 7 — Đã chốt regression 13/13 nhóm đạt, frontend 74/74 và build đạt; browser 28/28 trên desktop/laptop/tablet/mobile; backup/restore ba DB và kho ảnh đạt.
- [x] Giai đoạn 8 — Đã rà soát đúng ba business service/ba DB, REST không truy vấn chéo DB; các sequence đặt/hủy/bàn giao/trả và demo đã cập nhật; nêu rõ các giới hạn ngoài môi trường local.

Bản chạy chính giữ Gateway 8001: Rental/rental_db (0005), Equipment/equipment_db (0008), Revenue/revenue_db (rev0001). Đã đối chiếu giữ 8 tài khoản, 1 đơn cũ, 8 danh mục, 51 sản phẩm, 128 unit và hash 35 ảnh. Không tạo doanh thu cho đơn EXPIRED cũ.

Bằng chứng đã có: backup trước đổi echo-20261203T131117347312-audio-rental.erbackup; backup Revenue echo-20261203T132622122385-audio-rental.erbackup; restore Revenue cô lập khớp mọi số dòng/hash trong 45,66 giây. Migration thử dữ liệu tài chính/gia hạn không rỗng và các trường hợp pending bị từ chối; Revenue outage + Rental restart và mất ACK sau commit đã kiểm thử. XLSX được mở bằng parser độc lập: bảy sheet, tổng khớp bộ lọc, tên giống công thức giữ dạng chuỗi. Production Compose/TLS cục bộ và deploy/rollback tương thích đã đạt.

Các lượt trước đã phát hiện và sửa: fixture SQL/đường dẫn/nhãn không khớp hợp đồng mới; image kiểm thử chưa cập nhật khi thêm sheet Excel; biểu đồ gây tràn ngang laptop. Backup từ chối an toàn khi image cũ đang chạy không còn tag khôi phục; không bỏ qua kiểm tra image, không xóa dữ liệu để chạy lại. Các lượt FAIL được giữ là lịch sử; kết quả PASS cuối thuộc các lượt chạy lại sau sửa, không cộng lặp thành số ca duy nhất.

Kết quả chốt 04/12/2026: bộ hồi quy 13/13 nhóm không có nhóm lỗi, frontend 74 ca đạt, build đạt; bản ghi Playwright cuối là passed, failedTests rỗng, tổng 28 ca trên bốn viewport. Ca Revenue bổ sung khi sản phẩm đổi tên/chuyển danh mục đạt: top toàn bộ gộp đúng theo product_id, top từng danh mục vẫn đúng, snapshot lịch sử giữ nguyên. Hai ca Revenue DB và ca thống kê timezone/quý/Excel được chạy lại đạt sau sửa này. Không bỏ các kiểm tra bảo mật, khóa lịch, custody hoặc dữ liệu để đạt PASS.

Backup chính cuối: echo-20261203T135112553489-audio-rental.erbackup đã xác minh mã hóa/checksum; kiểm tra bản chạy chính giữ số dòng và hash 35 ảnh, không ghi dữ liệu kiểm thử vào DB chính. Diễn tập mới ngày 04/12 dùng project echo-revenue-tests có ledger và ảnh bằng chứng không rỗng; restore sang echo-restore-revenue-b188fbc1:18096 khớp mọi số dòng/revision/hash trong 46,14 giây. Main vẫn phục vụ cổng 8001, đủ ba business service healthy; không có blocker local đang mở trong phạm vi đã kiểm thử.

Chưa kiểm chứng bên ngoài: GitHub Actions từ xa, máy chủ/domain/HTTPS công khai, lịch backup OS và offsite thật. Không tự triển khai các môi trường ngoài ứng dụng này.


File này theo dõi các công việc còn lại, dựa trên danh sách đã thống nhất trong chat. Tại thời điểm lập danh sách, hệ thống đã có bản chạy local, 75 test tự động đạt và 44 báo cáo kiểm thử. Những kết quả đó là nền tảng; không tự động chứng minh các hạng mục bên dưới đã hoàn thành.

## Triển khai yêu cầu hoàn tiền thủ công ngày 2026-12-02 — đang thực hiện

Yêu cầu đầy đủ: infrastructure/requirements-manual-refunds.txt. Thay đổi đã được người dùng cho phép: hoàn tiền mới do ADMIN chuyển khoản thủ công, không gọi VNPAY Refund API; phần thanh toán VNPAY vẫn tạm hoãn. Không reset/reseed, không tạo báo cáo Markdown. Đối chiếu ngày 03/12: DB local hiện đã ở Rental 0004 / Equipment 0007 / Payment 0002, vẫn 8 users / 51 sản phẩm / 128 unit / 35 ảnh; record triển khai local cũ chưa được cập nhật. Đang kiểm chứng và đồng bộ bộ image/bản local cuối cùng.

- [x] Sửa ba lỗi sản phẩm trong source/test: giữ ID tạo mới và ID từng upload, GET xác minh trước thử lại, theo dõi nhiều ảnh, giữ ảnh thành công/ảnh đại diện; CREATE/UPDATE trùng tên trả 409 đúng constraint; rollback transaction; bộ lọc theo tab/tài khoản có một nguồn params.
- [x] Equipment migration 0006 thêm registry ảnh; 0007 thêm unique nội dung theo sản phẩm, không sửa migration đã áp dụng. Không ghi đè ảnh cũ, retry cùng ID/content không tạo file/record mới.
- [x] Kiểm thử mới giai đoạn 1: 3 API regression mới + 1 API ảnh cũ đạt 4/4; frontend 71/71 và build đạt; browser product-recovery 16/16 trên bốn viewport (4 kịch bản/viewport), exit 0. Chưa dùng số này để chứng minh refund mới đã hoạt động.
- [ ] Các tình huống biên bổ sung upload/hết phiên/restart và hồi quy cuối sẽ tiếp tục ở giai đoạn 3/7.
- [x] Giai đoạn 2, luồng chính: Payment 0002/Rental 0004, nghĩa vụ theo giao dịch thực thu, hủy giải phóng stock độc lập, quyền chủ khoản/ADMIN, claim độc quyền, snapshot, QR local, bằng chứng private, xác nhận idempotent, audit và giữ legacy review. API manual-refunds 15/15, cancellation 2/2, frontend 75/75 và build đạt; kiểm thử mở rộng addendum/migration/hồi quy đang chạy.
- [x] Giai đoạn 3, browser luồng mới: product-recovery 16/16 và manual-refunds 8/8 trên desktop/laptop/tablet/mobile; gồm mất phản hồi, reload, hết phiên và restart Payment. Lượt toàn bộ sau thay đổi bổ sung đang chạy tiếp, chưa dùng các con số này thay kết quả hồi quy cuối.
- [ ] Giai đoạn 4: backup mới, schedule installer/check/uninstall, offsite cấu hình/test riêng, restore bao gồm bằng chứng hoàn tiền; chưa cài lịch OS hoặc gửi dữ liệu ra ngoài máy.

Xác minh 03/12: `scheduled_run.py` chạy tay thành công (không cài lịch OS), backup mới `echo-20261203T011102060582-audio-rental.erbackup`, AES-GCM/manifest/checksum và image pin hợp lệ, giữ 8 users / 1 order / 51 sản phẩm / 128 unit / 35 ảnh. Đã restore chính bản local này vào project riêng echo-restore-local-da886c5522, đối chiếu toàn bộ số dòng/revision/hash file, services-ready 42,36s; mọi container clone đã dừng, không ghi đè DB nguồn. Bản test có bằng chứng hoàn tiền không rỗng tiếp tục được nghiệm thu trong rehearsal cuối.
- [x] Giai đoạn 5 trong phạm vi local: đo đủ chín kịch bản ở bốn mức trước/sau, tối ưu truy vấn khả dụng, kiểm tra intent/stock và công bố cả chỉ số xấu đi. SLO 100 VU/server thật chưa đạt, giữ mục riêng chưa hoàn thành bên dưới.
- [x] Giai đoạn 6 trong phạm vi local (03/12): production Compose/TLS/private DB và volume hoàn tiền đã smoke test đạt; check_release.py exit 0, v1→v2→rollback tương thích, từ chối schema gateway cũ trước dừng writer, giữ user/hash/ID. CI đã gọi test manual-refund/legacy migration trong runner và browser/restore volume mới; remote Actions, server/domain/HTTPS công khai chưa nghiệm thu.
- [ ] Giai đoạn 7: hồi quy cuối, tài liệu/checklist và nâng cấp local giữ nguyên dữ liệu.

Hồi quy cuối 03/12 sau rebuild Payment: verify_regression.py đạt 16/16 phiên, 0 phiên lỗi (129 backend/policy/security duy nhất + 76 frontend = 205; không cộng 12 Equipment case được lặp khi thử hai worker). Recovery 4/4, migration/drift 9/9 và migration legacy 5/5 ghi riêng; build đạt. Outbox mới có 18 API/manual-refund tests đạt, bao gồm quota event mới/cũ; case đặt thuê từng quá 45s đã chạy lại đạt mà không tăng deadline. Browser 68 case và rehearsal có private refund evidence đang chạy, chưa tính là đạt trước kết quả thực.

Kiểm thử bổ sung mất ACK COMMIT ngày 03/12 tái hiện 2 lỗi file trên fixture: ảnh sản phẩm và bằng chứng hoàn tiền có metadata đã commit nhưng bị nhánh cleanup xóa file khi commit() báo lỗi kết nối. Mỗi service có hai case trước/sau COMMIT: baseline 1 đạt/1 lỗi; không ảnh hưởng dữ liệu main. Fixture lỗi đã phục hồi đúng file giả từ bytes gốc, không xóa metadata/historical record. Đã sửa giữ file bất biến khi kết quả COMMIT chưa rõ để ledger/retry xác minh và tái sử dụng; chờ kiểm thử bản sửa. Không dùng lượt 205 trước bổ sung này để khẳng định 4 case mới đã đạt.

Bổ sung kiểm chứng 02/12: API hoàn thủ công mở rộng đạt 16/16, gồm bổ sung bằng chứng có audit sau hoàn tất và trigger chống sửa/xóa nghĩa vụ/audit/file metadata. Migration legacy trên DB mới riêng đạt 5/5: giữ trường tài chính, đóng băng kết quả gateway chưa rõ, replay không nhân lịch sử, không drift và từ chối downgrade. Security/policy/backup/schedule unit đạt 31/31 bằng Python venv; frontend 75/75 và build đạt. Lượt runner 16 phiên đầu có 3 phiên FAIL: 1 assertion gateway cũ còn chờ PENDING và 2 phiên host dùng nhầm Python không có pytest; không phải lượt xanh. Assertion đã đổi theo hợp đồng mới, host tests chạy lại bằng venv đạt; sẽ chạy toàn bộ runner cuối. Script tải lần đầu lỗi setup KeyError do DTO public không lộ giá bồi thường; sửa fixture test, chưa ghi nhận số đo từ lượt lỗi.

Backup trước nâng cấp local `echo-20261202T121243060267-audio-rental.erbackup` đã mã hóa/verify; đối chiếu 8 users, 1 order, 51 products, 128 units, 35 ảnh. Restore bản test có private refund evidence vào project riêng echo-restore-bde3da85b3 đạt toàn bộ row counts/revisions/hash, kiểm quyền HTTP ảnh private và phục hồi BOOKING đúng một lần. RTO services 42,06s, nghiệp vụ 48,41s. Copy offsite mô phỏng cùng máy đạt checksum, không tích offsite thật. Script schedule Windows/systemd/cron đã có render/install/check/uninstall, ba unit checks đạt; Windows check xác nhận task chưa được cài. Không thay lịch OS.

Lịch sử trong lượt này: runner baseline hoàn tất backend/policy/security/recovery/migration và frontend 66 đạt; bước build bị lẫn thay đổi frontend đang làm nên exit 1 (lỗi type index params), không gọi là một lượt baseline 14/14 xanh. Đã sửa type và build lại đạt; test mới ban đầu có sai locator/type RTL và một race route.abort trong harness, đã sửa và chạy lại. Upload đồng thời phát hiện chặn ASGI loop khi chờ DB lock; đã đưa toàn bộ giao dịch/file vào threadpool với session riêng, giải phóng khóa trước khi trả về loop; API concurrency và 16 browser sau sửa đều đạt. Không xóa các kết quả FAIL.

### Đo tải tách kịch bản 02/12/2026

Ghi nhận lỗi kiểm chứng 03/12: lượt runner sau khởi động lại Docker có 2 phiên FAIL (manual migration dùng container.Image/config digest không còn chạy được; một test React điều hướng vượt mốc đợi 1s khi chạy 16 môi trường JSDom song song). Không sửa lịch sử thành PASS. Đã sửa resolver image theo đúng platform manifest, cấm tự pull/build thay image khi migration/restore, thêm 2 unit case cho digest mất/tag đã chuyển; migration chạy lại 5/5 đạt. Giảm worker test frontend về 4, không đổi worker nghiệp vụ hay assertion; frontend đầy đủ 76/76 đạt. Lượt trước còn có lỗi thụt dòng assertion gateway do chỉnh test; đã sửa và gateway 10/10 đạt. Đang chạy lại runner và browser đầy đủ.

Lượt lặp tiếp theo phát hiện một case đặt thuê chưa đạt khi backlog có hàng trăm event test giao lại lỗi. Đã bổ sung quota outbox (tối đa 20 event mới gần nhất + phần còn lại công việc cũ nhất, tổng 30), không xóa event cũ hoặc tăng worker tài chính; thêm kiểm thử bảo đảm cả mới/cũ được chọn. Chờ xác minh trace và chạy lại sau rebuild, chưa gọi lượt lỗi là đạt. Resolver image còn giữ nhánh Docker classic dùng digest chính xác đã chạy được; thêm test tương thích, không dùng tag mới thay image cũ.

Đã chạy load_scenarios.py baseline và after, mỗi lượt 36 tổ hợp (9 kịch bản × 10/25/50/100 VU), 6.845 request, 0 lỗi hệ thống/timeout. Mỗi lượt 370 ý định BOOKING (185 đủ kho + 185 tranh một unit), 189 hoàn tất và 181 từ chối thiếu kho đúng nghiệp vụ; không overlap, không nhân order khi gửi lặp cùng ID. Không cộng lượt lặp thành test mới. Docker Desktop local 6 CPU, 8.327.901.184 bytes RAM; lấy mẫu CPU/RAM/DB/SQL/backlog, không phải server riêng.

Bảng là **giá trị lớn nhất của P95 từng endpoint trong nhóm**, đơn vị ms; thứ tự 10 / 25 / 50 / 100 VU, không phải P95 gộp nhóm.

| Kịch bản | Trước | Sau |
|---|---|---|
| Đăng nhập | 1844 / 4187 / 8922 / 15281 | 1531 / 3797 / 6891 / 13329 |
| Danh mục | 141 / 468 / 1000 / 2750 | 156 / 375 / 922 / 3078 |
| Tìm kiếm / chi tiết | 141 / 531 / 1047 / 2813 | 235 / 640 / 1015 / 3266 |
| Khả dụng / báo giá | 203 / 484 / 1328 / 2937 | 110 / 375 / 1422 / 2797 |
| Đặt thuê: quote / tiếp nhận | 203 / 625 / 1156 / 3547 | 187 / 703 / 1766 / 3015 |
| Tranh thiết bị cuối | 297 / 859 / 2265 / 3219 | 281 / 516 / 1641 / 3391 |
| Truy vấn ADMIN | 219 / 610 / 1516 / 3406 | 203 / 562 / 1297 / 3016 |
| Danh sách / chi tiết hoàn | 281 / 907 / 2063 / 3891 | 187 / 531 / 1782 / 3218 |
| Ảnh sản phẩm | 469 / 640 / 641 / 1406 | 391 / 406 / 750 / 1469 |

Tối ưu: API availability dùng SQL COUNT và chỉ đọc hold còn hiệu lực, không tải toàn bộ Unit ORM hoặc expire/commit trên mỗi GET. Worker/transaction giữ chỗ vẫn xử lý expire và exclusion constraint như cũ; test hold đã xác nhận, lịch liền nhau và unit hỏng đạt, Equipment DB 7/7. Ở 100 VU availability median 1.188→609 ms, P95 2.937→2.797 ms; chưa đạt mục tiêu dưới 2s. Quote 2.312→2.125 ms. Không quy mọi dao động tải khác cho thay đổi này.

Tách Saga: tiếp nhận đặt thuê 100 VU P95 2.891→2.688 ms; hoàn tất Saga P95 23.688→34.453 ms, đã chậm hơn trong lượt sau dù mọi ý định kết thúc và không trùng thiết bị. Worker xử lý bền vững theo đợt/khóa, dữ liệu test tích lũy trên máy dùng chung; chưa khẳng định nguyên nhân duy nhất hoặc tăng worker tài chính tùy tiện. SQL window 5 phút không là latency riêng từng request. Giữ nguyên Argon2/4 hash jobs, JWT/phân quyền và connection pool. Login enqueue 50/s trong Gateway test 200r/s/burst=5; production vẫn 5r/m/IP. Lượt burst tức thời trước đó bị Gateway từ chối ở 25 VU và đã dừng; không gọi là đạt.

- [x] Đo đủ bốn mức/chín nhóm, phân tích/tối ưu/chạy lại và kiểm tra an toàn dưới tải.
- [ ] Nghiệm thu SLO 100 VU/server thật: chưa đạt/chưa có server. API đọc ở 10–25 VU lượt sau dưới 1s; 50–100 VU có nhóm vượt mục tiêu. Burst đăng nhập 100 VU vẫn P95 13,329s. Cần số đo trên phần cứng đích và kế hoạch năng lực trước khi công bố phục vụ 100 người đồng thời.

## Rà soát lại ngày 2026-12-02 — ngoài API VNPAY

Phạm vi: kiểm tra và ghi nhận, chưa sửa mã ứng dụng. Các ca gây lỗi chỉ tạo dữ liệu riêng trong audio-rental-tests; không sửa sản phẩm/tài khoản/đơn của bản đang dùng. Git sạch trước rà soát. Không chạy lại toàn bộ 40 browser hoặc toàn bộ recovery/load trong lượt này; kết quả ngày 2026-11-30 giữ là lịch sử.

- [x] Kiểm tra hiện tại: các service/DB/Gateway healthy; auth cùng origin/no-store qua Gateway đạt; frontend 66/66 và build đạt; policy/security/backup unit 25/25; Equipment/category 18/18 và stabilization 12/12. Tổng 121 test hiện có đạt. Các tình huống bổ sung dưới đây vẫn phát hiện lỗi, không suy ra test xanh là hết lỗi.
- [ ] **P2 — Sửa tên sản phẩm trùng tên trả HTTP 500.** Đã tạo hai sản phẩm test rồi PUT tên sản phẩm thứ nhất bằng tên sản phẩm thứ hai: thực tế 500, mong đợi 409/thông báo trùng rõ ràng. services/equipment-service/app/main.py:150 commit không bắt IntegrityError như nhánh create. Cần rollback/catch lỗi unique và thêm regression cho UPDATE trùng tên.
- [ ] **P2 — Tạo sản phẩm và upload ảnh lỗi bị lưu một phần, không retry được trong form.** Browser thật: file khai báo PNG nhưng nội dung sai làm upload trả 422; metadata sản phẩm đã được POST lưu trước đó (đếm được 1 dòng). Bấm Lưu lại tiếp tục POST tạo mới nên trả 409. frontend/src/admin.tsx:35 không giữ ID sản phẩm đã tạo khi upload thất bại. Cần giữ ID/chuyển sang cập nhật hoặc cho retry riêng ảnh và thông báo phần nào đã lưu; thêm test ảnh lỗi/mất mạng khi upload.
- [ ] **P2 — Bộ lọc danh mục trong kho hiển thị sai sau reload.** Browser thật: chọn danh mục, reload; select hiển thị Tất cả (value rỗng) nhưng request /admin/types vẫn mang category_id đã lưu. frontend/src/admin.tsx:16 dùng state riêng categoryFilter trong khi usePage khôi phục params từ localStorage. Cần một nguồn trạng thái bộ lọc cho từng tab và kiểm tra reload/chuyển tab.
- [ ] **Vận hành — backup hiện bị quá hạn.** /admin/system của bản cổng 8001 trả BACKUP_FAILED_OR_STALE; bản verified gần nhất tại 2026-11-30T10:30:46Z, ngưỡng 26 giờ. Chưa có lịch backup tự động/đích offsite hoạt động. Đây là cảnh báo tuổi backup, không kết luận archive hỏng; chưa tự chạy backup mới trong lượt rà soát.
- [ ] **Hiệu năng cần cải thiện/nghiệm thu:** số đo gần nhất 100 VU có P95 11,203s, không đo lại tải ngày 2026-12-02. Chưa có SLO/số đo server thật để xác nhận khả năng phục vụ thực tế.
- [ ] **Môi trường bên ngoài chưa nghiệm thu:** server/domain/HTTPS công khai, reboot và truy cập mạng khác, GitHub Actions từ xa, lịch backup/offsite/kênh cảnh báo ngoài ứng dụng.

Ưu tiên sửa tiếp: lỗi lưu sản phẩm/ảnh một phần → lỗi UPDATE trùng tên → bộ lọc sau reload → lịch backup/offsite và kiểm tra sức tải server. Các ghi nhận đã đạt phía dưới vẫn giữ đúng ngày/lần chạy; phần chức năng quản trị được mở lại do các lỗi mới trên.

## Trạng thái kiểm chứng gần nhất — 2026-11-30

- [x] Bản local đã cập nhật tại cổng 8001. Migration Rental 0003/Equipment 0005 được áp dụng tuần tự; fingerprint tài khoản, sản phẩm, giá và unit trước/sau giữ nguyên; ảnh cũ không bị ghi đè. Không reset/reseed dữ liệu. Gateway auth và bộ seed 35 sản phẩm/96 unit, 35 ảnh được kiểm tra đạt.
- [x] Lượt hồi quy đầy đủ ngày 2026-11-29: 14/14 phiên đạt; 95 backend/policy/security + 62 frontend = 157 case duy nhất, 4 recovery và 9 migration checks đạt; build đạt. 12 API Equipment chạy lại trong phiên hai worker không được cộng thành case mới.
- [x] Sau sửa race khi đổi phiên và phản hồi cũ: frontend 65/65, policy/security 25/25 và build đạt ngày 2026-11-30. Ba case frontend mới kiểm tra đổi tài khoản trong lúc retry, phản hồi PENDING đến sau COMPLETED và quote đến sau unmount. Không cộng lại 25 policy/security đã nằm trong 95 backend.
- [x] Giỏ giữ nguyên khi BOOKING đang PENDING hoặc thất bại; chỉ xóa khi xác nhận COMPLETED của đúng giỏ. Kết quả đã hoàn tất nhưng mất response được phục hồi bằng ID cũ; quote mới không tạo ý định mới. Kết quả cũ không ghi đè acknowledgment/trạng thái kết thúc mới hơn.
- [x] Hồi quy 2026-11-30: 13/14 nhóm đạt ở lượt đầu, worker chạy lại 15/15 đạt sau sửa precondition. Tổng kết quả cuối 95 backend/policy/security + 66 frontend = 161 case duy nhất, recovery 4/4, migration 9/9 và build đạt. Giữ nguyên lịch sử runner lượt đầu exit 1; không đổi thành 14/14 xanh trong cùng một lượt. Lỗi ban đầu có 1 test worker gia hạn nhận 409 vì bắt đầu trước khi Saga trước kết thúc dù đơn đã CONFIRMED. Đã bổ sung chờ idle qua API và chi tiết response khi assertion lỗi, giữ nguyên yêu cầu 3×202/một extension; đã chạy lại đạt. Không sửa quy tắc nghiệp vụ hoặc ép trạng thái để vượt kiểm tra.
- [x] Browser mở rộng ngày 2026-11-30: 40/40 đạt, exit 0, 11 phút; 10 kịch bản × desktop/laptop/tablet/mobile, 0 failed/skip/retry. Tổng 161 pytest/Vitest + 40 browser = 201 case duy nhất; 4 recovery và 9 migration checks tính riêng. Lịch sử: Lượt trước dừng sau khi phát hiện fixture đổi thời điểm nhận trước khi đơn CONFIRMED; đã sửa thứ tự chờ trạng thái. Lần tiếp tục đầu tiên ngày 2026-11-30 bị chặn do Docker chưa chạy, không tính là lỗi nghiệp vụ hay lượt đạt.
- [x] Release/rollback ngày 2026-11-30 đạt exit 0: deploy v1 -> v2 -> rollback v1 trên Compose production/DB riêng; schema không tương thích bị từ chối; ID/hash/tài khoản giữ nguyên; TLS localhost có verify, internal route trả 404. Lượt đầu lỗi in Unicode Windows được giữ là lượt lỗi, không tính PASS.
- [x] Backup local mới ngày 2026-11-30: backups/echo-20261130T102934320225-audio-rental.erbackup, 70,77s, authenticated encryption/checksum/inventory verify đạt. Giữ 8 tài khoản, 1 đơn, 51 sản phẩm/128 unit và 35 ảnh; schema 0003/0005/0001. Các dịch vụ sau backup healthy. Key nằm riêng trong .secrets, không nằm trong archive/Git.
- [x] Restore chính snapshot local mới vào echo-restore-main-bde01cee ngày 2026-11-30 đạt: toàn bộ counts/revisions và hash ảnh khớp, admin cũ đăng nhập/identity đúng, catalog hoạt động, internal route bị chặn. RTO 52,42s. Môi trường restore dừng sau kiểm tra, dữ liệu gốc không thay đổi. Bằng chứng ảnh private/Saga pending đầy đủ vẫn tham chiếu rehearsal ngày 2026-11-29.
- [ ] Chưa nghiệm thu GitHub Actions từ xa, server/domain/TLS công khai, reboot server, đích backup ngoài máy và lịch backup server. Các việc này cần môi trường bên ngoài; tiếp tục các việc local độc lập.

## Đợt ổn định ứng dụng 2026-11-28 — nghiệm thu local ngày 2026-11-30

- [x] Baseline: `.venv\Scripts\python infrastructure/scripts/verify_regression.py` — 12 phiên, 0 phiên lỗi; 74 test backend/policy/security + 44 frontend = 118 test đạt, 4 recovery và 9 migration checks đạt; build đạt. Chỉ dùng làm mốc trước sửa, không dùng để chứng minh tính năng mới.

Yêu cầu đầy đủ: infrastructure/requirements-stabilization.txt. Đây là phần theo dõi chính của đợt mới, giữ nguyên lịch sử phía dưới. Không tạo báo cáo Markdown riêng; kết quả chạy in terminal. Không sửa thuật toán Payment Service; các mục 2 và 5 cùng công việc liên quan giữ tạm hoãn đến đợt cuối.

- [x] Nhóm sửa lỗi A/B đầu tiên: lưu ID/payload phục hồi theo tài khoản, chống đổi payload khi chưa rõ kết quả; HTTP 401 tập trung/403 giữ phiên/late-401 không làm mất phiên mới; báo giá batch có chữ ký và kiểm tra giá dưới khóa trước phân bổ; lịch được gửi với +07:00. Lệnh: `npm --prefix frontend test` 55/55 đạt (có kiểm thử mới), `npm --prefix frontend run build` đạt; pytest integration test_equipment + test_categories + test_cart_quotes 21/21 đạt. Test cũ đã đổi mock HTTP theo hợp đồng báo giá mới, không giảm yêu cầu nghiệp vụ. 2 test UI lỗi do chờ nhãn nút trước khi refresh xong đã sửa sang chờ trạng thái ổn định và chạy lại đạt.
- [x] Test business-time chạy riêng ở Asia/Ho_Chi_Minh, UTC, Asia/Tokyo, America/New_York, Europe/London: 1/1 mỗi môi trường, gồm mốc DST và chuyển ngày UTC. Đây là 1 case chạy 5 môi trường, không cộng thành 5 case khác nhau.
- [x] 2026-11-29: thêm API/UI khách hàng chỉ đọc, phân trang server mặc định 20/cap 100, lịch sử và chẩn đoán Saga; kho ảnh bền vững/upload kiểm tra nội dung, giữ nguyên ảnh cũ. 8 test mới (7 Rental integration + 1 Equipment pagination) đạt; dataset 215 dòng, aggregate, quyền sở hữu và ảnh được kiểm chứng. Migration replay/drift: 9/9 đạt. Frontend sau phân trang: 57/57 đạt; build đạt.
- [x] 2026-11-29: 2 test health/correlation đạt; metrics nội bộ yêu cầu service token, màn hình health yêu cầu ADMIN. 3 test snapshot encryption/tamper/traversal/refuse live restore đạt; đây chưa thay thế restore thực.
- [x] 2026-11-29: `check_production.py` đạt Compose/version/không publish backend-DB/TLS có xác minh certificate tự ký riêng/redirect HTTP/chặn internal route. Chỉ là smoke test cấu hình local, không phải server thật.
- [x] Browser mở rộng đã chốt 40/40 ngày 2026-11-30. Các lượt 8/8 trước đó chỉ là lịch sử trung gian. Các lỗi harness đã phát hiện: chờ kết quả tìm kiếm, locator select và fixture quá hạn vi phạm end>start; đã sửa harness, không sửa quy tắc nghiệp vụ để làm test xanh.
- [x] Công cụ backup/restore, log/rotation, production/TLS và release/rollback đã kiểm chứng local. Workflow CI đã có mã và các lệnh được kiểm chứng local; Actions từ xa/server thật vẫn chưa nghiệm thu, được giữ mở tại giai đoạn 7.
- [x] 2026-11-29: browser E2E thực 32/32 trên desktop/laptop/tablet/mobile, 8 kịch bản mỗi viewport. Hai kịch bản bổ sung quản trị kho/health/diagnostics và explicit resend đã đạt riêng desktop; đang đưa vào lượt cuối 40 case sau cập nhật.
- [x] 2026-11-29: `backup/rehearsal.py` khôi phục thành công project riêng echo-restore-506085f63a. Đối chiếu toàn bộ số dòng/revision ba DB, checksum archive và hash mọi file; tải lại ảnh sản phẩm tùy chỉnh và ảnh bằng chứng có quyền đúng; Saga BOOKING đang chờ phục hồi đúng một Item/reservation. RTO services-ready 58,08s; đến khi xác minh phục hồi nghiệp vụ 70,56s. Không ghi đè môi trường đang dùng. Các lần đầu phát hiện/sửa thiếu volume, test secret restore và network edge của Gateway; chưa tính các lần đó là đạt.
- [x] Giai đoạn 5 — công cụ backup/restore local: snapshot khi dừng ingress/writer/worker, mã hóa AES-GCM/key riêng, manifest/hash, retention chỉ sau verify, restore project mới và kiểm tra phục hồi thực. Đích offsite và lịch chạy trên server chưa được triển khai thực; RPO 24h vẫn là mục tiêu, không phải kết quả đã đo.
- [x] 2026-11-29: lượt hồi quy sau sửa harness đạt 14/14 phiên, 0 phiên lỗi; 93 backend/policy/security + 57 frontend = 150 case duy nhất lúc chạy, không cộng 12 case Equipment được lặp trong phiên workers. Workers: 15/15 (12 API cũ + 3 replay mới) với hai worker Rental/Equipment; worker phụ Rental loại PAYMENT/DEBT/CANCEL và financial housekeeping. Recovery 4/4, migration 9/9; build đạt. Lần trước thất bại do dùng chung account có công nợ giữa các bài mới và stdout Windows cp1252; đã tách account, không xóa công nợ, cấu hình UTF-8 và chạy lại đạt.
- [x] 2026-11-29: đo tải 10/25/50/100 VU, lượt đầu 185 intent/185 order duy nhất, 0 overlap và 0 intent chưa kết thúc; 0 lỗi/timeout ở cả 4 mức. P95 lần lượt 187 / 1719 / 5484 / 14235 ms. Login đang giữ connection trong lúc Argon2; đã đưa đọc account ra giao dịch ngắn, giới hạn hash jobs=4, giữ tham số hash. Lượt đo lại đủ bốn mức cũng đạt đối chiếu 185/185; ở 100 VU RPS 21,10→34,87, P95 14235→11203 ms, mean 5969,59→2693,38 ms. Đây là burst có đăng nhập, chưa phải cam kết 100 người dùng đáp ứng nhanh trên server thật. Hồi quy đầy đủ sau tối ưu auth đã đạt ngày 2026-11-29; lượt cuối ngày 2026-11-30 đang chạy.
- [x] 2026-11-29: thêm timing SQL không lưu query/parameters, cap/window 10.000 mẫu/5 phút; 14 test infra/observability sau tối ưu auth đạt. Snapshot tests mở rộng: 5/5 đạt, gồm retention không xóa backup project khác/legacy/partial và từ chối chính sách xóa sạch. File .erbackup chỉ được công bố sau verify, tên có project và microseconds; 2 case retention mới chưa nằm trong con số 150 của lượt trước.
- [x] Phần nghiệm thu mở rộng của A/B: test desktop mới đã đạt lost-response/hết phiên/restart/bàn giao rồi trả sớm với cùng payload/ID; đã sửa lỗi frontend chặn RETURN sau khi HANDOVER đã hoàn tất. Bản sửa có 66 test frontend đạt; đang chạy hồi quy toàn bộ và bốn viewport. Lịch sử trước đó: browser với mất response/hết phiên giữa thao tác; hồi quy cuối toàn bộ/restart/handover-return sau các thay đổi mới. Chưa dùng baseline cũ để tích mục này.
- [x] Giai đoạn 1: baseline; ID thao tác ổn định/phục hồi; giỏ cập nhật từ backend và bảo vệ báo giá; giờ Việt Nam thống nhất. Unit/API và browser fault/restart đã có bằng chứng, không dùng baseline thay nghiệm thu mới.
- [x] Giai đoạn 2: HTTP 401 tập trung, 403 không đăng xuất, phục hồi thao tác theo tài khoản không tự gửi lại; kiểm tra late-response/đổi phiên và explicit resend sau restart đạt.
- [ ] Giai đoạn 3 được mở lại ngày 2026-12-02: có 3 lỗi quản trị sản phẩm/ảnh/bộ lọc đã tái hiện ở mục rà soát mới. Trước đó đã tích ngày 2026-11-30 với bằng chứng dataset >200, quyền sở hữu, API/UI; giữ các kết quả cũ là lịch sử, chưa nghiệm thu lại sau sửa.
- [x] Giai đoạn 4: browser E2E thực trên môi trường riêng, 40/40 trên desktop/laptop/tablet/mobile và tình huống lỗi. Không dùng test mock frontend để thay bằng chứng browser thật.
- [x] Giai đoạn 5: backup nhất quán DB/ảnh, checksum/retention/mã hóa; restore riêng và đối chiếu dữ liệu đã đạt như bằng chứng phía trên.
- [x] Giai đoạn 6 trong phạm vi local: log/correlation/rotation, health/worker/ngưỡng cảnh báo ADMIN, đo 10/25/50/100 VU, tối ưu hash/login và kiểm thử hai worker nghiệp vụ. Chưa có kênh cảnh báo ngoài hệ thống hoặc số đo server thật.
- [ ] Giai đoạn 7 tổng: chưa đủ môi trường nghiệm thu vận hành công khai.
  - [x] Production Compose riêng/version tags, migration có khóa, TLS local/redirect/private routes đã kiểm chứng.
  - [x] Release v1/v2/rollback v1 và từ chối schema không tương thích trên môi trường production riêng đạt 2026-11-30.
  - [x] Workflow CI đã có các bước build/regression/browser/restore/release, dùng secret và DB riêng; các lệnh đang được kiểm chứng local.
  - [x] Hướng dẫn Linux, firewall, secret, domain/certificate, backup, cập nhật và xử lý sự cố đã có trong docs/operations.md.
  - [ ] Chạy Actions từ GitHub và triển khai/kiểm tra server-domain-HTTPS-reboot từ mạng ngoài: chưa có môi trường/quyền truy cập.
  - [ ] Cài lịch backup và đích offsite thực trên server: chưa có đích do người vận hành cung cấp.
- [x] Giai đoạn 8 trong phạm vi local: đồng bộ tài liệu, hồi quy cuối sau sửa các lỗi được tìm thấy, 201 case duy nhất + 4 recovery/9 migration checks, checklist và phân loại các việc còn lại. Không tuyên bố nghiệm thu server công khai hoặc toàn bộ yêu cầu ngoài phạm vi.
- [ ] Triển khai server thực: chưa có thông tin server/domain, không mua hay chuyển dữ liệu tự động; tiếp tục các việc độc lập.

## Rà soát hiện trạng ngày 2026-11-28

Snapshot lịch sử lúc bắt đầu rà soát; các ô trong phần này giữ nguyên. Tiến độ hiện tại xem phần cập nhật 2026-11-30 và các mục 1–12 phía dưới.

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
- [x] Rà soát cách tạo, lưu và tái sử dụng `operation_id` trên frontend và backend.
- [x] Giữ nguyên ID khi thử lại cùng một thao tác sau lỗi mạng; chỉ tạo ID mới cho ý định nghiệp vụ mới.
- [ ] Kiểm thử tạo đơn và gia hạn khi service đã xử lý nhưng phản hồi bị mất.
- [ ] Kiểm thử bàn giao và trả thiết bị khi phản hồi bị mất hoặc service restart giữa thao tác.
- [ ] Kiểm thử hủy đơn khi thao tác liên quan đang chờ đối soát.
- [ ] Xác minh không phát sinh đơn, phiên thanh toán, công nợ hoặc biên bản trùng.
- [ ] Lưu báo cáo kiểm thử và cập nhật tài liệu liên quan.

**Điều kiện hoàn thành:** thử lại và recovery giữ đúng kết quả nghiệp vụ, không tạo dữ liệu trùng hoặc quyết định thất bại chỉ dựa trên timeout.

**Ghi chú/bằng chứng:** Chưa xử lý trong checklist này. Các điểm cần sửa phải được phân biệt với trường hợp mới cần kiểm thử thêm.

## 2. Đối soát thanh toán và hoàn tiền

- [ ] Hoàn thành mục 2.
- [ ] Đối soát thanh toán VNPAY: tạm hoãn; trạng thái kết thúc/retry/xác minh merchant thật theo mục 5.
- [x] Quản lý nghĩa vụ hoàn thủ công, liên kết khoản thu thực tế; backend khóa amount, chống tạo nghĩa vụ trùng.
- [x] CUSTOMER cung cấp ngân hàng; ADMIN tiếp nhận độc quyền, QR local, bằng chứng private và xác nhận thủ công chống trùng. Chưa rõ chuyển khoản giữ NEEDS_REVIEW, chỉ mở lại sau xác minh chưa chuyển.
- [x] Kiểm thử API và browser các luồng mới bằng fixture riêng; không coi là bằng chứng ngân hàng đã chuyển tiền thật.
- [ ] Kiểm chứng migration legacy và toàn bộ hồi quy/monitoring sau thay đổi; không retry gateway refund cũ và không cho hoàn thủ công legacy chưa rõ kết quả.

**Điều kiện hoàn thành:** từng khoản thu/hoàn tiền truy được nguồn gốc và trạng thái; kết quả chưa rõ được giữ để đối soát, không tự coi là thành công. Nghiệm thu gateway thật được theo dõi riêng ở mục 5.

**Ghi chú/bằng chứng:** Yêu cầu 02/12/2026 thay hoàn tự động bằng MANUAL_BANK_TRANSFER. Không còn lấy refund gateway timeout/retry làm điều kiện cho khoản hoàn mới. Xem phần tiến độ đầu file và docs/MANUAL_REFUNDS.md; bằng chứng mới chỉ in terminal.

## 3. Màn hình và thao tác còn thiếu

- [ ] Hoàn thành mục 3.
- [ ] Đối chiếu toàn bộ màn hình CUSTOMER/ADMIN với phạm vi yêu cầu ban đầu.
- [x] Bổ sung API và màn hình danh sách/tìm kiếm khách hàng cơ bản.
- [x] Cho phép ADMIN xem đơn thuê và công nợ theo khách hàng.
- [x] Hoàn thiện phân trang, tìm kiếm và lọc các danh sách cần thiết.
- [x] Hiển thị chi tiết thao tác đang lỗi, trạng thái retry và thông tin phù hợp với từng vai trò.
- [ ] Cho khách tiếp tục phiên thanh toán công nợ đang hoạt động khi phiên còn hợp lệ.
- [x] Kiểm tra phân quyền, quyền sở hữu và việc không lộ mã/UUID thiết bị vật lý cho CUSTOMER.
- [ ] Kiểm thử giao diện/API liên quan và lưu báo cáo mới.

**Điều kiện hoàn thành:** CUSTOMER và ADMIN thực hiện được các nghiệp vụ thuộc phạm vi trên giao diện, không cần gọi API thủ công. Không bổ sung chat, khuyến mại, đánh giá hoặc chức năng ngoài phạm vi ban đầu.

**Ghi chú/bằng chứng:** Khách hàng chỉ đọc, aggregate, phân trang mặc định 20/tối đa 100, lọc/tìm/sort, diagnostics Saga và ảnh đã triển khai/kiểm thử. Các nội dung đã hẹn đợt sau giữ mở.

## 4. Kiểm thử toàn bộ quy trình trên trình duyệt

- [ ] Hoàn thành mục 4.
- [x] Kiểm thử đăng ký, đăng nhập, đăng xuất và route guard. Hoàn thành 2026-11-27: 14 test frontend ở 48.md và browser với API thật ở 50.md; trang auth riêng, chỉ hiện shell sau đăng nhập.
- [x] Kiểm thử chọn thiết bị, lịch thuê, giỏ và tạo đơn.
- [ ] Kiểm thử gia hạn, hủy và hiển thị trạng thái hoàn tiền.
- [x] Kiểm thử ADMIN quản lý thiết bị, bàn giao, thay thế và điều chỉnh hạn trả.
- [x] Kiểm thử trả toàn bộ, hỏng/mất, upload và truy cập ảnh bằng chứng.
- [ ] Kiểm thử công nợ, tiếp tục thanh toán và tải PDF.
- [x] Kiểm thử nhập sai, mất mạng, bấm lặp và không đủ quyền.
- [x] Kiểm tra các luồng chính trên desktop và điện thoại.
- [ ] Lưu bằng chứng và báo cáo, ghi rõ bước nào dùng IPN mô phỏng.

**Điều kiện hoàn thành:** từng luồng CUSTOMER/ADMIN có kết quả browser E2E trong môi trường đã nêu. Giao dịch VNPAY Sandbox thật phải có bằng chứng riêng ở mục 5; API tests không thay thế browser E2E.

**Ghi chú/bằng chứng:** Browser 40/40 trên bốn viewport đã đạt trong phạm vi local của đợt này; dùng TESTONLY và fixture có kiểm soát cho các điều kiện đầu vào đã mô tả trong docs/testing/README.md. Các nội dung ngoài phạm vi vẫn để mở, không dùng kết quả này để nghiệm thu dịch vụ bên ngoài.

## 5. Nghiệm thu VNPAY Sandbox thật

- [ ] Hoàn thành mục 5.
- [ ] Có tài khoản merchant Sandbox và cấu hình `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` trong môi trường cục bộ/server phù hợp.
- [ ] Có URL IPN HTTPS công khai và Return URL được cấu hình đúng.
- [ ] Thực hiện giao dịch Sandbox thật cho tiền thuê.
- [ ] Thực hiện giao dịch Sandbox thật cho gia hạn và công nợ gộp.
- [ ] Xác minh callback/đối soát, amount, merchant, trạng thái đơn và chứng từ.
- [ ] Kiểm chứng xử lý callback trùng và các kết quả không thành công phù hợp với Sandbox.
- [ ] Nghiệm thu đối soát thanh toán thực tế với merchant (tiền thuê, gia hạn, công nợ); đang tạm hoãn.
- [ ] Lưu báo cáo và mã tham chiếu an toàn; không lưu secret, mật khẩu hoặc token vào báo cáo/Git.

**Điều kiện hoàn thành:** kết quả thu tiền được xác minh và khớp dữ liệu merchant. Chỉ tạo URL, browser redirect hoặc callback mô phỏng không đủ để tích hoàn thành. Đã loại bỏ điều kiện VNPAY Refund API theo yêu cầu 02/12/2026; hoàn thủ công thuộc mục 2.

**Tạm hoãn theo yêu cầu:** thanh toán Sandbox/IPN/đối soát chưa nghiệm thu, không yêu cầu credentials trong đợt này; không tích mục 5.

## 6. Cấu hình production và bảo mật khi đưa lên web

- [ ] Hoàn thành mục 6.
- [x] Tạo cấu hình production riêng, giữ cấu hình local sử dụng được.
- [ ] Cấu hình tên miền, HTTPS, proxy và các URL callback.
- [x] Quản lý secrets và RSA keys riêng cho môi trường server, không đưa vào Git/image/log.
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
- [x] Viết script backup ba database.
- [x] Backup private evidence volume cùng metadata liên quan.
- [ ] Lưu bản sao ngoài server chạy ứng dụng.
- [ ] Chốt lịch chạy, thời gian giữ bản sao và mức mất dữ liệu/thời gian khôi phục chấp nhận được.
- [x] Theo dõi kết quả backup và phát hiện backup thất bại.
- [x] Khôi phục thử vào môi trường riêng, không ghi đè dữ liệu đang vận hành.
- [ ] Đối chiếu đơn, giao dịch, chứng từ và ảnh sau khôi phục; lưu báo cáo.

**Điều kiện hoàn thành:** có bản backup sử dụng được và bằng chứng restore thành công. Volume Docker trên cùng server chưa thay thế backup.

**Ghi chú/bằng chứng:** snapshots.py và rehearsal.py đã backup/restore project riêng, đối chiếu counts/revisions/hash ảnh và phục hồi Saga; retention 7 daily/4 weekly được kiểm thử, mã hóa/key riêng. Đích offsite/lịch server vẫn chưa được cấu hình thực.

## 9. Theo dõi vận hành

- [ ] Hoàn thành mục 9.
- [x] Bổ sung log có operation ID và thông tin lỗi đủ để điều tra, không chứa bí mật.
- [x] Cấu hình xoay vòng/giới hạn dung lượng log.
- [x] Theo dõi health service, database và dung lượng ổ đĩa.
- [ ] Theo dõi Saga/payment/refund bị treo hoặc retry kéo dài.
- [x] Bổ sung thông tin vận hành cần thiết trên màn hình ADMIN.
- [ ] Cấu hình cách cảnh báo phù hợp và kiểm thử tình huống lỗi thực tế.
- [ ] Lưu hướng dẫn xử lý sự cố và báo cáo kiểm thử.

**Điều kiện hoàn thành:** phát hiện được service lỗi, giao dịch treo và ổ đĩa gần đầy; quản trị viên có đủ thông tin để xử lý.

**Ghi chú/bằng chứng:** Health/admin diagnostics, log JSON/correlation/rotation, ngưỡng lỗi/đĩa/worker/Saga/backup và hướng dẫn xử lý đã được kiểm thử local. Không triển khai giám sát nghiệp vụ bị tạm hoãn hoặc kênh thông báo bên ngoài.

## 10. Đo tải và điều chỉnh tài nguyên

- [x] Hoàn thành mục 10.
- [x] Xác định các kịch bản và mức tải cần phục vụ.
- [x] Viết bài kiểm thử nhiều khách xem danh mục, xem khả dụng và tạo đơn.
- [x] Kiểm thử tranh thiết bị đồng thời dưới tải và kiểm tra tính đúng của dữ liệu.
- [x] Đo thời gian phản hồi, tỷ lệ lỗi, CPU/RAM và số kết nối PostgreSQL.
- [x] Điều chỉnh giới hạn tài nguyên, worker và connection pool dựa trên số liệu.
- [x] Chạy lại sau điều chỉnh; số liệu so sánh in terminal và ghi tại phần cập nhật, không tạo báo cáo file.
- [x] Ghi rõ tải đã đo được và giới hạn của môi trường đo.

**Điều kiện hoàn thành:** có số liệu thực tế về sức tải; không suy diễn concurrency test nhỏ hoặc Docker healthy thành số người dùng hệ thống chịu được.

**Ghi chú/bằng chứng:** Đã đo 10/25/50/100 VU trên project test, đối chiếu 185 intent/185 order, 0 overlap, không còn intent load treo sau drain. Sau tối ưu giao dịch đọc/hash login, 100 VU P95 11,203s, RPS 34,87; 50 VU chạy riêng P95 3,907s, RPS 46,12, 0 lỗi/timeout. CPU/RAM/DB/SQL timing lấy mẫu terminal; không cam kết sức tải server thật. Không tăng replica financial worker.

## 11. Cập nhật phiên bản và kiểm thử tự động

- [ ] Hoàn thành mục 11.
- [ ] Thêm CI chạy các kiểm thử/build phù hợp và lưu kết quả.
- [x] Quản lý phiên bản image và cấu hình triển khai để tái lập được.
- [x] Tách/kiểm soát bước chạy migration khi cập nhật hoặc tăng số replica.
- [x] Rà soát worker khi tăng replica, kiểm chứng không xử lý trùng.
- [x] Viết quy trình cập nhật và quay lại phiên bản ứng dụng trước khi có lỗi.
- [x] Kiểm chứng tương thích schema khi rollback ứng dụng; không tự downgrade/xóa DB.
- [x] Rà soát deprecation: chuyển root_path sang tham số Uvicorn; cảnh báo transport HTTPX của TestClient trong test cũ còn được ghi nhận, không che warning hoặc đổi transport ngoài phạm vi.
- [ ] Chạy thử quy trình và lưu báo cáo.

**Điều kiện hoàn thành:** có thể cập nhật theo quy trình đã kiểm chứng, bảo toàn dữ liệu và có cách phục hồi khi bản mới lỗi.

**Ghi chú/bằng chứng:** Đã có runner regression cục bộ; chưa có CI/CD và quy trình release được nghiệm thu.

## 12. Tài liệu và nghiệm thu cuối

- [ ] Hoàn thành mục 12.
- [x] Cập nhật kiến trúc, sơ đồ database và tài liệu API theo mã nguồn cuối.
- [x] Đối chiếu các bảng đang hợp nhất với yêu cầu ban đầu và cách trình bày/nghiệm thu đồ án.
- [x] Cập nhật hướng dẫn chạy local, production, secrets, backup, cập nhật và xử lý sự cố.
- [ ] Hoàn thiện kịch bản demo CUSTOMER/ADMIN và dữ liệu demo phù hợp.
- [x] Chạy regression cuối trên phiên bản được bàn giao.
- [ ] Kiểm thử trên server, gồm các điều kiện nghiệm thu VNPAY thực tế ở mục 5.
- [ ] Kiểm tra mục lục, số thứ tự, nội dung và việc loại bí mật khỏi báo cáo kiểm thử.
- [x] Lập danh sách rõ phần đạt, chưa đạt, giới hạn môi trường và việc cần bàn giao tiếp.
- [x] Cập nhật toàn bộ checkbox và bằng chứng trong file này theo kết quả thực tế.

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

## Phân loại bàn giao ngày 2026-11-30

- **Đã triển khai và kiểm thử local đạt:** các giai đoạn 1–6 trong phạm vi đợt ổn định và giai đoạn 8; bảo toàn dữ liệu khi migration/cập nhật; frontend 66, backend/policy/security 95, browser 40, recovery 4, migration 9; backup/restore, TLS và release/rollback cô lập đã có kết quả thực.
- **Đã chuẩn bị nhưng chưa đủ điều kiện nghiệm thu bên ngoài:** production Compose, quy trình Linux/HTTPS/reboot, workflow GitHub Actions, công cụ offsite và hướng dẫn lịch backup server.
- **Chưa triển khai thực:** đích offsite, lịch backup và kênh thông báo vận hành ngoài ứng dụng trên server; không có lịch hay dịch vụ bên ngoài được tạo tự động.
- **Bị chặn bởi môi trường/quyền truy cập:** chưa có server/domain/certificate công khai hoặc một lần Actions từ xa được chạy trong phạm vi chat này. Không tự mua dịch vụ, push mã hoặc chuyển dữ liệu local.
- **Tạm hoãn theo yêu cầu:** mục 2, mục 5 và các công việc liên quan đã thống nhất để đợt riêng; không tự chuyển sang làm sau giai đoạn 8.
- **Giới hạn hiệu năng còn cần nghiệm thu server:** 100 VU trên máy test không lỗi nhưng P95 sau tối ưu vẫn 11,203s; đây là số đo burst có đăng nhập, không phải cam kết đáp ứng nhanh cho 100 người dùng thường xuyên.
- **Lịch sử lỗi giữ nguyên:** fixture không chờ đủ trạng thái, lỗi stdout Windows, Docker chưa chạy và lỗi frontend chặn bước RETURN sau HANDOVER đã được ghi nhận; các lượt FAIL không bị đổi thành PASS. Kết quả đạt ở trên thuộc các lần chạy lại sau sửa, không cộng số lượt lặp vào số case duy nhất.


## Dữ liệu doanh thu demo — 04/12/2026

- [x] Nạp thật vào revenue_db cho giai đoạn 05/11–03/12/2026: 100 mã đơn DEMO, 193 sự kiện, 256 dòng, 39 sản phẩm/8 danh mục; không tạo đơn Rental/khách hàng và không sửa tồn kho.
- [x] Snapshot trước nạp: backups/echo-20261204T034228981574-audio-rental.erbackup đã xác minh.
- [x] Ghi qua Revenue event API, giữ nguyên trigger bất biến và kiểm fingerprint; gửi lại toàn bộ cùng plan không tạo trùng.
- [x] Đối chiếu ngày/tháng/quý/năm, loại khoản, sản phẩm, danh mục, mã đơn, 13 trang mặc định và Excel bảy sheet/256 dòng; parser độc lập đọc Excel và tổng khớp 204.215.417 đ.
- [x] Hướng dẫn thao tác và số liệu kỳ vọng đã bổ sung trong docs/testing/README.md.

Tổng bộ mẫu: RENTAL 175.790.000 đ; OVERDUE 1.775.417 đ; doanh thu cho thuê 177.565.417 đ; COMPENSATION 26.650.000 đ; tổng ghi nhận 204.215.417 đ. Dữ liệu demo được cộng vào báo cáo hiện tại và nhận diện bằng tiền tố DEMO-20261105-20261203.

Lượt ghi đầu gặp 502 khi service vừa khởi động lại sau backup, chưa có event nào được gửi. Đã bổ sung chờ Revenue sẵn sàng, dùng lại backup đã xác minh và tiếp tục thành công; không bỏ qua lỗi hoặc seed lại bằng cách reset dữ liệu.


## Rút gọn tiêu đề trang chức năng — 04/12/2026

- [x] Bỏ tiêu đề đầu trang trên toàn bộ trang chức năng ADMIN/CUSTOMER; gỡ khung tiêu đề rỗng, giữ nút thao tác, tiêu đề biểu đồ và nhãn nhập liệu.
- [x] Giữ tên trang dưới dạng aria-label cho main để hỗ trợ truy cập, không chiếm diện tích hiển thị.
- [x] Frontend 74/74 test và build đạt; kiểm tra trình duyệt chỉ đọc 24 lượt trang trên ADMIN/CUSTOMER, độ rộng 1366/390: không còn H1, thứ tự sidebar giữ nguyên, không ghi DB.
- [x] Đã cập nhật container frontend bản chính ở cổng 8001; 256 dòng doanh thu demo giữ nguyên.

Chỉ triển khai mục 1 theo yêu cầu. Các mục 2–5 được kiểm tra để giải thích, không đổi thứ tự menu, sức khỏe hệ thống, lịch thuê hoặc quy tắc trạng thái. Tại thời điểm kiểm tra: 0 reservation active, 1 đơn lịch sử EXPIRED; lịch thuê đã có API/bảng nhưng chưa có dữ liệu giữ thiết bị đang hoạt động. Sắp nhận lọc CONFIRMED, đang thuê lọc HANDED_OVER.

## Bộ lọc, lịch thuê và dữ liệu nghiệp vụ thật — 04/12/2026

- [x] Đưa Tổng quan lên đầu sidebar ADMIN theo yêu cầu mới, giữ giao diện không có tiêu đề trang dư thừa.
- [x] Báo cáo doanh thu có nút Lọc: thay đổi lựa chọn chỉ cập nhật bản nháp; bấm Lọc mới áp dụng và về trang 1. Phân trang và Xuất Excel sử dụng bộ lọc đã áp dụng. Bấm lại Lọc làm mới dữ liệu.
- [x] Sửa lỗi 500 lịch thuê do SQLAlchemy không xác định được đường JOIN; chỉ định Reservation làm FROM và điều kiện nối Unit/EquipmentType. Lỗi vẫn tái hiện khi không có dữ liệu, vì vậy nhận định trước đó chỉ dựa vào số reservation bằng 0 chưa đủ.
- [x] Không hiển thị “Chưa có lịch thuê” khi API lỗi hoặc đang tải. Giữ nguyên ngưỡng giám sát; cảnh báo warning màu vàng, critical màu đỏ. Cảnh báo backup ngoài máy vẫn được giữ vì chưa cấu hình đích ngoài máy.
- [x] Snapshot trước nạp dữ liệu đã xác minh: backups/echo-20261204T041039210232-audio-rental.erbackup.
- [x] Nạp qua API thật: 4 CUSTOMER, 1 danh mục/3 sản phẩm riêng, 18 unit, 12 đơn Rental trong khoảng nhận 04/12/2026–01/01/2027. Kết quả 10 CONFIRMED, 2 CANCELLED, 17 reservation active; không thay đổi stock cũ.
- [x] Kiểm tra 4 tài khoản chỉ thấy 3 đơn của mình, không đọc được đơn người khác. Đơn mới chưa bàn giao không có doanh thu ghi nhận; 256 dòng doanh thu demo cũ vẫn giữ nguyên và tổng Excel 204.215.417 đ khớp.
- [x] Frontend 77/77, Equipment integration 13/13, observability 2/2, browser desktop offline/revenue 2/2 đạt. Trình duyệt bản chính xác nhận thứ tự menu, lịch có dòng thật, draft không gửi report request, áp dụng lọc có tổng đúng, không lỗi JavaScript/critical alert. Build và git diff --check đạt.

Tài khoản/mật khẩu test nằm trong .secrets/workflow-demo-accounts.json (tệp riêng tư, không commit). Đơn đầu 7447c757-49ab-4df5-99f1-43005eec8a2f nhận lúc 12:30 ngày 04/12/2026 giờ Việt Nam. Có thể kiểm tra lịch/hủy ngay; bàn giao chỉ khi đến giờ nhận, không đổi đồng hồ hoặc bỏ quy tắc nghiệp vụ. Hướng dẫn thao tác nằm trong docs/testing/README.md.

## Làm lại biểu đồ doanh thu — 04/12/2026

- [x] Thay biểu đồ cột kéo ngang bằng SVG co giãn theo khung; toàn bộ các mốc dữ liệu được giữ nguyên, có trục giá trị/vạch chia và nhãn ngày, tháng, quý, năm rút gọn.
- [x] Bỏ số tiền dày đặc trên đầu từng cột và đoạn mô tả phía trên biểu đồ. Rê chuột hoặc focus bàn phím xem số tiền chính xác của từng khoản; giữ chú giải ba màu.
- [x] Thu gọn biểu đồ tròn, hiển thị tổng ở giữa và số tiền/tỷ trọng từng khoản bên dưới. Số tiền tổng quan không bị ngắt dòng giữa các chữ số.
- [x] Giữ nút Lọc và Excel theo bộ lọc đã áp dụng; nhãn cách gộp của biểu đồ chỉ đổi khi dữ liệu mới tải xong, tránh gắn nhãn quý lên dữ liệu ngày cũ trong lúc tải.
- [x] Frontend 80/80 test và build đạt. Browser bản chính ở 1920/1366/390 kiểm tra 29 cột, không tràn ngang trang/biểu đồ, tooltip bàn phím, chuyển quý và trạng thái rỗng; không lỗi JavaScript. Đã cập nhật frontend cổng 8001, không ghi hay thay đổi dữ liệu DB trong đợt này.

## Thu gọn đầu trang và liên kết bộ lọc — 04/12/2026

- [x] Giảm đệm đầu nội dung trang còn 20px, bỏ margin đầu dư; gom tab đơn thuê với nút đặt thuê và đưa tìm kiếm/sắp xếp lên cùng một hàng ở desktop. Mobile tự xuống hàng.
- [x] Đưa Xuất Excel cạnh Lọc trong cùng form bộ lọc doanh thu, không còn hàng nút riêng phía trên. Xuất Excel là type=button nên không tự áp dụng bản nháp.
- [x] Revenue options cung cấp category_ids theo snapshot lịch sử của từng sản phẩm trong DB Revenue. Sản phẩm từng chuyển danh mục vẫn lọc được trong các danh mục đã phát sinh doanh thu, không ghi đè lịch sử.
- [x] Ô Sản phẩm chỉ hiện sản phẩm thuộc danh mục đang chọn; đổi danh mục xóa lựa chọn không phù hợp, giữ sản phẩm nếu còn phù hợp; Tất cả mở lại toàn bộ sản phẩm. Thay đổi này vẫn là bản nháp cho đến khi bấm Lọc.
- [x] Frontend 81/81, regression Revenue lịch sử danh mục 1/1 và build đạt. Browser bản chính ở 1366/390 trên ADMIN/CUSTOMER: đầu nội dung cách 20px, bộ lọc gọn, Excel trong form, không giữ sản phẩm khác danh mục, report trả đúng danh mục, không tràn ngang/lỗi JavaScript. Đã cập nhật Revenue/frontend cổng 8001; không sửa dữ liệu nghiệp vụ trong đợt này.

## Tên file Excel doanh thu — 04/12/2026

- [x] Tên tải xuống có khoảng ngày, cách thống kê, tên danh mục/sản phẩm khi chọn, loại khoản/mã đơn khi lọc, thời điểm xuất giờ Việt Nam đến mili giây; bỏ tên chung cố định.
- [x] Tên file lấy bộ lọc đã áp dụng cùng truy vấn export, không lấy bản nháp; bỏ ký tự không hợp lệ trên Windows và giới hạn độ dài tên thành phần.
- [x] Frontend 82/82 và build đạt. Browser cổng 8001 tải thật ba file: toàn bộ, bản nháp chưa áp dụng và danh mục+sản phẩm+tiền thuê; tên khác nhau theo thời điểm và khớp bộ lọc. Đã cập nhật frontend.

## Thay sản phẩm mẫu bằng sản phẩm thật và tạo lại doanh thu — 04/12/2026

Yêu cầu bổ sung của người dùng: xóa bộ sản phẩm mẫu cũ sau khi thêm sản phẩm thật và tạo doanh thu ảo mới. Phần này thay thế các số liệu demo và hướng dẫn đơn mẫu trước đó; tài khoản đăng nhập được giữ lại.

- [x] Tìm trên web, đối chiếu tên/model/ảnh trong cùng thẻ sản phẩm nguồn Thomann, tải 80 ảnh thật 600×600; không tạo ảnh AI. Lưu nguồn, hash và ID sản phẩm/ảnh trong infrastructure/data/web-products-20261204.json.
- [x] Nhập qua API sản phẩm, upload ảnh và tạo unit: 80 mẫu thật, 8 danh mục × 10 mẫu, 240 unit, 80 bản ghi ảnh; giá thuê tạm 30.000–290.000 đ/24 giờ để người dùng chỉnh. Ảnh nằm trong kho hệ thống, không hotlink web.
- [x] Sao lưu trước thay thế: backups/echo-20261204T133315172384-audio-rental.erbackup đã xác minh. Chỉ xóa sau khi nhập đủ và kiểm ảnh mới.
- [x] Xóa 54 sản phẩm/146 unit cũ, 13 đơn mẫu cùng lịch/Saga liên quan, 193 sự kiện/256 dòng doanh thu mẫu cũ và danh mục DEMO_WORKFLOW. Giữ 12 hồ sơ tài khoản và schema tài chính legacy. Reset cục bộ được khóa phạm vi theo baseline đã xác minh, dừng ingress/workers, không tắt trigger bất biến, không đưa reset vào ứng dụng/start.bat.
- [x] Sao lưu danh mục mới trước tạo doanh thu: backups/echo-20261204T134315783643-audio-rental.erbackup đã xác minh; có 80 sản phẩm/240 unit/80 ảnh, doanh thu 0.
- [x] Tạo bộ Revenue demo mới prefix DEMO-REAL-20261105-20261203: 29 ngày, 100 mã đơn báo cáo mẫu, 193 sự kiện, 256 dòng, đủ 80 sản phẩm/8 danh mục. Đây là dữ liệu báo cáo mẫu trong DB, không phải đơn đặt thuê thực của khách.
- [x] Đối chiếu: tiền thuê 170.890.000 đ, quá hạn 1.651.665 đ, doanh thu cho thuê 172.541.665 đ, bồi thường 17.190.000 đ, tổng ghi nhận 189.731.665 đ. Replay không nhân đôi; ngày/tháng/quý/năm, danh mục/sản phẩm/loại khoản/mã đơn và Excel bảy sheet/256 dòng khớp tổng.
- [x] Browser 1366/390: mỗi danh mục đúng 10, đủ 80 ảnh tải thành công và khớp tên/URL nguồn đã nhập; không lỗi JavaScript/tràn ngang. Ảnh hiển thị contain, không bị cắt. Browser xuất thật ba Excel theo bộ lọc mới, tên tải xuống mô tả đúng dữ liệu.
- [x] Kiểm DB: mọi dòng doanh thu tham chiếu sản phẩm hiện hành, hai trigger readonly vẫn bật, không còn đơn/lịch mẫu cũ; ba service hoạt động, không critical alert. Build, py_compile và diff check đạt. start.bat không tự nạp lại sản phẩm mẫu cũ.

Các plan cũ chuyển vào storage/operations/catalog-before-real-20261204; docs/testing/README.md đã thay bằng hướng dẫn bộ dữ liệu hiện hành. Không dùng các tổng tiền/ID đơn cũ ở những mục lịch sử trên để đối chiếu bộ mới.

## Dọn dự án và bỏ cảnh báo offsite chưa cấu hình — 04/12/2026

- [x] Bỏ cảnh báo OFFSITE_NOT_CONFIGURED theo yêu cầu. Giữ kiểm tra backup local lỗi/quá hạn và offsite đã cấu hình nhưng chưa xác minh. Dọn type/nhãn giám sát hoàn tiền không còn sử dụng.
- [x] Xóa mã Payment/frontend/test lịch sử đã nghỉ, báo cáo triển khai cũ, công cụ report đã vô hiệu hóa, bộ seed sản phẩm giả và test tương ứng, script stress dùng hợp đồng/cổng cũ, các script migration/reset dữ liệu chỉ dùng một lần và văn bản yêu cầu triển khai cũ.
- [x] infrastructure/legacy chỉ còn hai file đang được dùng: Compose restore snapshot Payment cũ và schema SQL phục vụ kiểm thử migration bảo toàn dữ liệu. Không xóa migration/schema đang cần cho hệ thống hiện hành.
- [x] Dọn ảnh SVG mẫu không còn được tham chiếu, cache, file kiểm thử tạm, nguồn ảnh tải tạm và các plan trạng thái cũ. Giữ một SVG fixture dùng trong browser test, manifest nguồn 80 sản phẩm thật và plan doanh thu hiện hành.
- [x] Giữ hai snapshot main gần nhất: echo-20261204T141249156730-audio-rental.erbackup (80 sản phẩm/240 unit/80 ảnh DB/256 dòng doanh thu) và echo-20261204T134315783643-audio-rental.erbackup. Xóa snapshot/test-status cũ; các đường dẫn snapshot và báo cáo ở mục lịch sử phía trên không còn là file được lưu local.
- [x] Kiểm tra sau dọn: frontend 82/82; Rental DB 8/8 gồm ba ca offsite tùy chọn; Equipment DB 7/7; archive preservation 1/1; snapshot unit 12/12; browser desktop đặt/hủy, bàn giao/trả, doanh thu và Excel 2/2. Build ba image Rental/Equipment/frontend đạt.
- [x] Đã cập nhật bản chính cổng 8001: health không có alert, giữ nguyên 80 sản phẩm và tổng Revenue demo 189.731.665 đ; backup local verified. README và hướng dẫn kiểm thử đã cập nhật theo các file thực sự còn dùng.
- [ ] Xóa toàn bộ .test-artifacts và frontend/dist sau kiểm thử: bộ kiểm duyệt tự động của công cụ từ chối cả lệnh xóa có kiểm tra đường dẫn và cách xóa từng file đã liệt kê, chỉ trả lý do “blocked by policy”. Hai thư mục vẫn tồn tại; không thử vượt chặn. Chúng là file tạm/build output, không nằm trong runtime đã triển khai.

Giữ dữ liệu/ảnh thật, .env/.secrets, dependencies, công cụ backup/restore và bộ test hiện hành. GitHub không bị thay đổi bởi đợt dọn local này.

## Địa chỉ giao hàng, phí cố định và sắp xếp admin — 05/12/2026

- [x] Đưa Tổng quan và các mục kinh doanh lên trước; Thao tác hệ thống, Sức khỏe hệ thống ở cuối menu admin.
- [x] Bắt buộc địa chỉ giao hàng 10–500 ký tự, lưu bản nháp theo tài khoản và lưu snapshot trên đơn; hiển thị cho khách/admin.
- [x] Phí cố định 30.000 đ/đơn do backend tính, không miễn phí, không cho client sửa; tách tiền thuê, ship và tổng.
- [x] Doanh thu ghi ship đúng một lần khi bàn giao; trả/retry không tính lại. Phân bổ ship theo sản phẩm, không tăng lượt thuê hay doanh thu cho thuê. Excel có địa chỉ và phí giao hàng.
- [x] Migration Rental 0006/Revenue rev0002 được triển khai; dữ liệu lịch sử giữ nguyên, không sửa sự kiện bất biến.
- [x] Thay bộ doanh thu mẫu cũ bằng DEMO-SHIP-20261105-20261203: 100 mã đơn báo cáo có địa chỉ, 193 sự kiện, 455 dòng; ship 3.000.000 đ, tổng 192.731.665 đ. Giữ 80 sản phẩm/240 unit và tài khoản. Đây là dữ liệu báo cáo mẫu, không phải đơn thuê thực.
- [x] Kiểm thử: frontend 84/84; migration 9/9; Saga 15 ca (không gồm pha outage); stabilization 11/11; Rental DB 8/8; Revenue DB 2/2; infrastructure 14/14. Kiểm tra outage/restart phục hồi đạt. Bổ sung chạy lại delivery 2/2 và rankings 1/1 sau sửa lọc SHIPPING.
- [x] Browser đặt/hủy, lưu địa chỉ, bàn giao/trả, doanh thu/Excel: bốn ca duy nhất trên desktop/mobile đạt; UI bản chính 1366/390 không tràn ngang. Đọc độc lập Excel: 7 sheet, 455 dòng, toàn bộ có địa chỉ; phí ship đúng 100 đơn và các tổng khớp DB.
- [x] Backup sau thay đổi đã xác minh: backups/echo-20261205T033434438134-audio-rental.erbackup. Bản trước migration vẫn giữ: echo-20261204T143402472606-audio-rental.erbackup.

## Sửa lịch giỏ thuê theo thời gian thực — 05/12/2026

- [x] Thay mốc bản nháp hết hạn bằng hiện tại + 60 phút, làm tròn lên 00/30 trong giờ mở cửa theo giờ Việt Nam; giữ lịch tương lai hợp lệ.
- [x] Vô hiệu hóa ngày/giờ nhận đã qua giới hạn, trả trước giờ nhận + 24 tiếng; chặn cả nhập ngày cũ thủ công. Đổi ngày nhận tự điều chỉnh ngày trả.
- [x] Cập nhật giới hạn khi quay lại cửa sổ và mỗi 15 giây; không thay dữ liệu đang gửi đơn. Backend cũng bắt buộc thuê ít nhất 24 tiếng.
- [x] Kiểm thử frontend 87/87, policy 19/19, API quote/delivery 6/6; build production đạt.
- [x] Browser bản chính 1366/390: bản nháp 28/11 tự chuyển về lịch hiện tại hợp lệ; min ngày và các option giờ cũ bị chặn, đổi ngày nhận đẩy ngày trả, không có cảnh báo lịch/tràn ngang. Đã cập nhật cổng 8001.

## Điều hướng giỏ thuê — 05/12/2026

- [x] Nút Quay lại ở trên cùng bên trái cho cả giỏ trống/có thiết bị, về trang chủ. Bỏ CTA Khám phá thiết bị/Tiếp tục chọn thiết bị trong giỏ.
- [x] Thông tin thanh toán khi nhận hàng có icon, nền xanh nhạt, tiêu đề đậm và giải thích trả trực tiếp cho nhân viên giao hàng.
- [x] Build đạt; kiểm tra browser bốn trường hợp giỏ trống/có thiết bị trên 1366/390: nút về đúng trang chủ, không tràn ngang. Đã cập nhật cổng 8001.

- [x] Giỏ thuê hiển thị ảnh thật theo image_url của sản phẩm, contain không cắt ảnh, fallback khi ảnh lỗi; căn riêng cho mobile. Build và browser 1366/390 xác minh đúng URL/ảnh tải được, không tràn ngang; đã cập nhật cổng 8001. Dòng phụ dưới Thanh toán khi nhận hàng đã bỏ theo yêu cầu.

## Số lượng còn lại trong danh mục — 05/12/2026

- [x] Rút gọn thành Còn a sản phẩm, bao gồm số 0. Danh mục luôn kiểm tra availability: lịch đã chọn nếu hợp lệ, hoặc lịch mặc định hiện tại + 60 phút và trả sau ít nhất 24 giờ.
- [x] Không ẩn dòng số lượng khi chưa có lịch hoặc khi API lỗi; có trạng thái đang kiểm tra/chưa tải được. Lỗi từng sản phẩm không làm mất số lượng toàn danh sách. Tự tải lại mỗi 30 giây và khi quay lại cửa sổ.
- [x] Frontend 88/88, build đạt; browser 1366/390 với bản nháp rỗng/hết hạn và đổi danh mục đều hiện đủ số lượng 20 sản phẩm/trang. Đã cập nhật cổng 8001.

## Điều chỉnh số lượng theo tồn kho vật lý — 05/12/2026

- [x] Thay logic theo lịch ở mục trước bằng stock_count do Equipment tính từ DB: active, NORMAL, chưa bàn giao. Danh mục/detail trả kèm số lượng, bao gồm 0, không cần lịch trong giỏ.
- [x] Bỏ toàn bộ request availability theo lịch trong trang danh mục; số lượng trả cùng sản phẩm, tải lại mỗi 30 giây/khi quay lại cửa sổ. Booking vẫn kiểm lịch và tránh cấp phát trùng như cũ.
- [x] Đã triển khai cổng 8001 và đối chiếu đủ 80 sản phẩm với DB: tổng 240 thiết bị còn trong kho. Frontend 88/88, Equipment DB 8/8. Browser 1366/390 không có lịch/có lịch hết hạn, đổi danh mục vẫn hiện số lượng; không dùng request availability theo lịch.

## Điều chỉnh số lượng thiết bị trong DB — 05/12/2026

- [x] Giữ 80 mẫu sản phẩm, thay số lượng đồng loạt 3 bằng 5–10 cho loa/micro/phụ kiện và 2–4 cho các nhóm còn lại. Tascam Model 2400, Elektron Outbox 8 và Behringer DEQ2496 Ultra-Curve Pro có 1 chiếc để thử hết hàng.
- [x] Tổng 354 unit có thể cho thuê: loa 71, micro 71, phụ kiện 71, amply 29, mixer 28, phát âm thanh 29, xử lý âm thanh 27, thu âm 28. Thực hiện qua API admin; thiết bị giảm số lượng được ngừng hoạt động có lịch sử, không xóa dữ liệu.
- [x] Kiểm tra stock_count của cả 80 sản phẩm qua API khớp kế hoạch; lưu trạng thái trước và thay đổi tại storage/operations/stock-adjustment-20261205.json, cập nhật stock_units trong manifest. Doanh thu, ảnh và giá giữ nguyên.

- [x] Thay logo sóng âm bằng hình loa nét trắng trên nền xanh, đồng bộ sidebar user/admin, đăng nhập/đăng ký và favicon. Build và browser kiểm tra các vị trí đạt, đã cập nhật cổng 8001.

## Sắp xếp giá sản phẩm — 05/12/2026

- [x] Thêm bộ chọn Mặc định / Giá thấp đến cao / Giá cao đến thấp cạnh tìm kiếm danh mục user và ở Thiết bị & bảng giá admin. Sắp xếp theo giá thuê mỗi ngày từ backend, giữ danh mục/từ khóa, quay về trang 1 khi đổi.
- [x] Build đạt; browser user/admin 1366/390 kiểm tra hai chiều giá, giá hiển thị khớp response và giữ sắp xếp khi kết hợp danh mục Loa + tìm Alto. Đã cập nhật cổng 8001.

## Mô tả tiếng Việt cho toàn bộ thiết bị — 05/12/2026

- [x] Đối chiếu trang thông tin thực tế của đủ 80 model, viết 80 mô tả riêng bằng tiếng Việt, 73–87 từ/mẫu; tập trung công dụng, đặc tính và tình huống thuê, không viết quảng cáo bán hàng. Nội dung và URL nguồn: infrastructure/data/product-descriptions-20261205.json.
- [x] Lưu bằng API admin vào equipment_types.description đã có; không thêm schema/service. Trước cập nhật được lưu ở storage/operations/description-update-20261205.json. Đối chiếu trước/sau: các trường khác giữ nguyên, kho vẫn 354 thiết bị.
- [x] Cửa sổ chi tiết CUSTOMER có phần Mô tả sản phẩm dưới giá, trước thông số, dễ đọc trên desktop/mobile. ADMIN thêm/sửa qua ô Mô tả sản phẩm hiện hành, textarea tăng chiều cao, giới hạn đúng 5000 ký tự backend.
- [x] Frontend 88/88, build đạt. Browser đọc đủ 80 mô tả desktop khớp DB; kiểm tra bốn model trên mobile không tràn ngang. Admin mở và lưu mô tả hiện có thành công, ô mô tả ở form thêm nhập được; không tạo sản phẩm test trên DB chính. Đối chiếu các trường sau admin lưu vẫn nguyên. Đã cập nhật cổng 8001.

## Chặn số lượng thuê vượt kho — 05/12/2026

- [x] Nút cộng/chi tiết tính cả số đã có trong giỏ; số nhập bị giới hạn theo stock_count, đạt trần thì khóa nút thêm, hết hàng không thêm được.
- [x] Giỏ dùng max_quantity từ báo giá backend để chặn tăng vượt số thực có hoặc số trống lịch; bản nháp cũ vượt trần được báo lỗi và không cho đặt, không tự xóa thiết bị khách đã chọn.
- [x] Backend kiểm tồn ngay cả khi chưa có lịch; không cấp token nếu quá số lượng. Có lịch chỉ đếm unit đồng thời trong kho và không trùng lịch. Cấp phát khóa/kiểm lại, loại unit đang khách giữ.
- [x] Frontend 90/90; API báo giá/cấp phát 18 ca duy nhất đạt sau cập nhật hợp đồng stock_count; Equipment DB 9/9, gồm tồn kho giao với lịch trống. Có test sửa token/số lượng và hai người đặt chiếc cuối.
- [x] Browser 1366/390: kho 2, nhập 6 chỉ được 2, thêm lặp bị chặn, sửa trong giỏ bị chặn và gọi quote không lịch vượt kho cũng bị từ chối. Đã cập nhật cổng 8001.

## Thay tự giới hạn bằng báo lỗi số lượng — 05/12/2026

- [x] Bỏ tự đổi số nhập vượt trần về số còn lại. Giữ nguyên giá trị đang nhập và hiện text đỏ Số lượng không được lớn hơn a sản phẩm; yêu cầu số nguyên dương.
- [x] Giá trị sai chỉ nằm ở ô nhập, không ghi nhận vào số lượng giỏ đã chấp nhận, không đưa lên báo giá/đặt đơn; khóa nút thêm/xác nhận đến khi sửa đúng. Áp dụng cả cửa sổ chi tiết và giỏ. Backend vẫn kiểm trần như trước.
- [x] Frontend 90/90, build đạt; browser 1366/390 kho 2 nhập 6 vẫn hiện 6 + lỗi đỏ, giỏ lưu 2 và nút bị khóa; sửa lại 2 thì lỗi biến mất và nút hoạt động. Đã cập nhật cổng 8001.

## Nút cộng trừ số lượng nằm ngang — 06/12/2026

- [x] Cụm trừ / ô số / cộng dùng chung ở chi tiết và giỏ, ẩn mũi tên số mặc định, nút cao 42px. Cộng khóa khi đạt trần hoặc số không hợp lệ; trừ khóa ở 1; hết hàng/đang gửi đơn khóa cả cụm. Phím mũi tên cũng tuân thủ giới hạn.
- [x] Nhập vượt vẫn giữ số để sửa và báo đỏ, không nhận vào giỏ. Có thể bấm trừ để giảm số nguyên vượt trần; chỉ nhận khi trở về mức hợp lệ.
- [x] Build đạt; 92/93 ca frontend đạt lần đầu, ca inventory-filters không liên quan đạt khi chạy lại file 3/3, không đổi mã ngoài phạm vi để xử lý lần chạy đó. Ba ca mới kiểm min/max, hết hàng và nhập sai đều đạt. Browser 1366/390 xác minh cộng/trừ ngang, khóa đúng giới hạn ở cả hai vị trí và giữ cảnh báo đỏ; đã cập nhật cổng 8001.

## Tạm cho phép admin bàn giao ngay — 06/12/2026

- [x] Bỏ điều kiện phải đến giờ nhận ở API bàn giao, giữ yêu cầu đơn CONFIRMED, quyền ADMIN, đối chiếu đủ mã, kiểm tình trạng/custody và chống thao tác lặp.
- [x] Lịch thiết bị được mở từ thời điểm giao sớm để phản ánh chiếm dụng thực; vẫn từ chối nếu đè lịch thuê trước đó. Ngày nhận/trả khách đã đặt và giá thuê giữ nguyên; doanh thu theo thời điểm giao thực.
- [x] Hai ca mới: đơn tương lai bàn giao ngay rồi trả thành công; giao sớm không chiếm thiết bị của lịch xác nhận trước. Toàn bộ offline-revenue/delivery 14 ca đạt, không chạy ca outage riêng trong lần này.
- [x] Build Rental/Equipment đạt; đã cập nhật cổng 8001, hai service healthy và kiểm tra mã đang chạy đã bỏ giới hạn giờ. Không tạo đơn test trên DB chính.

## Popup thêm vào giỏ — 06/12/2026

- [x] Thêm panel popup góc trên phải báo Đã thêm vào giỏ thuê, tên và số lượng vừa thêm; có nút đóng, tự ẩn sau 3,5 giây. Thêm lần mới cập nhật thông báo và đặt lại thời gian. Chỉ hiện sau khi thêm hợp lệ từ nút cộng hoặc chi tiết; giữ chặn vượt kho.
- [x] Build đạt; browser 1366/390 kiểm tra nội dung, đúng số lượng từ chi tiết, đóng thủ công/tự đóng và không tràn màn hình. Đã cập nhật cổng 8001.

## Báo đơn chờ bàn giao và doanh thu mặc định hôm nay — 06/12/2026

- [x] Menu admin Quản lý đơn thuê có badge đỏ số đơn CONFIRMED chờ bàn giao, ẩn khi 0, trên 99 hiển thị 99+. Dùng tổng từ API hiện có, độc lập bộ lọc danh sách, cập nhật 5 giây/khi quay lại cửa sổ và ngay sau thao tác admin hoàn tất. Không thêm service/schema/read-tracking.
- [x] Doanh thu mở mới mặc định Từ ngày = Đến ngày = hôm nay theo giờ Việt Nam, thay ngày đầu tháng. Bộ lọc khoảng ngày và nút Lọc/Excel vẫn hoạt động.
- [x] Frontend 95/95, build đạt. E2E hai phiên dùng DB test: tạo đơn tăng badge, hủy giảm badge; mở mới/reload doanh thu về hôm nay. Bản chính 1366/390 đối chiếu badge khớp DB (1 đơn chờ tại lúc kiểm tra) và ngày 06/12/2026; không ghi đơn test lên DB chính. Đã cập nhật cổng 8001.

## Đồng bộ ảnh sản phẩm trong admin — 06/12/2026

- [x] Thêm ảnh cạnh tên trong Thiết bị & bảng giá, Thiết bị vật lý, lịch thuê, đơn thuê và các bảng top/chi tiết doanh thu; ảnh xem trước cho sản phẩm đã chọn trong bộ lọc/form thêm thiết bị vật lý.
- [x] Bàn giao và trả có ảnh + tên + mã từng unit; thay/hủy/biên bản có tóm tắt sản phẩm bằng ảnh; modal bảo trì và lịch sử unit có ảnh. Ảnh dùng contain và fallback khi lỗi.
- [x] Provider admin dùng API Equipment hiện có, tải phân trang bao gồm sản phẩm ngừng hoạt động và tra theo type_id/product_id. Không sửa snapshot tên, dữ liệu giá, ảnh gốc hay nghiệp vụ. API lịch bổ sung type_id, không đổi schema.
- [x] Frontend 97/97; build Equipment/frontend đạt, ca API schedule kiểm type_id đạt. Browser 1366/390 kiểm ảnh tải được trong danh sách, thiết bị vật lý, bảo trì/lịch sử, lịch thuê, đơn, trả, biên bản và doanh thu; bàn giao/thay kiểm bằng fixture chỉ xem. Không ghi hay xử lý đơn trong DB chính. Đã cập nhật cổng 8001.
