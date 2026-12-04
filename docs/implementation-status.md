> Phần trạng thái cũ bên dưới là lịch sử trước 03/12/2026. Kiến trúc hiện hành là Rental/Equipment/Revenue; kết quả mới nằm trong KE_HOACH_HOAN_THIEN.md và tài liệu architecture/workflows. Các chức năng thanh toán/gia hạn/công nợ/hoàn tiền đã nghỉ.

# Tiến độ triển khai và bàn giao

> Thay đổi nghiệp vụ ngày 02/12/2026: hoàn tiền mới dùng chuyển khoản thủ công, không sử dụng VNPAY Refund API hoặc tự retry hoàn gateway. Phần dưới có số liệu và mô tả lịch sử ngày 30/11; các yêu cầu “refund merchant thật” trong lịch sử đã được thay thế. Hướng dẫn hiện hành: docs/MANUAL_REFUNDS.md; kết quả kiểm chứng mới và việc còn lại nằm trong KE_HOACH_HOAN_THIEN.md.

Cập nhật 2026-11-30. Gateway local dùng localhost:8001; test gateway 18090. Bản local đã cập nhật, giữ nguyên dữ liệu và kiểm chứng trong phạm vi đợt ổn định; trạng thái nghiệm thu chính xác nằm tại KE_HOACH_HOAN_THIEN.md, không suy ra từ các số test lịch sử.

Đã bổ sung phục hồi intent theo tài khoản, báo giá backend, giờ Việt Nam, 401/403 tập trung, khách hàng chỉ đọc, phân trang và lịch sử/chi tiết Saga, kho ảnh/upload, health/log/correlation/rotation. Có công cụ backup/restore cô lập, production override, TLS smoke test, release/migration/rollback có kiểm tra schema và workflow CI. Backup/restore dữ liệu và ảnh, phục hồi Saga, TLS local cùng deploy v1/v2/rollback tương thích schema đã chạy đạt trên môi trường riêng. Bản backup local mới ngày 2026-11-30 được mã hóa/verify và restore project mới trong 52,42s; counts/revisions/hash ảnh khớp và tài khoản cũ đăng nhập được. Dữ liệu hiện có được bảo toàn.

40/40 lượt browser E2E đã đạt trên bốn viewport ngày 2026-11-30, gồm giỏ/lịch, giá thay đổi, mất phản hồi, hết phiên, gia hạn, bàn giao/điều chỉnh, thay thiết bị, trả sớm/hỏng/mất/quá hạn và chứng từ hiện có. Kết quả cuối: 95 backend/policy/security + 66 frontend + 40 browser = 201 case duy nhất, thêm 4 recovery và 9 migration checks. Lượt regression đầu có 1 lỗi precondition worker; nhóm worker chạy lại đạt 15/15 sau sửa fixture, các nhóm còn lại và build đạt. Lịch sử lỗi được giữ tại checklist. Không coi đây là bằng chứng của server công khai; chưa có lần chạy Actions từ xa hoặc server/domain được nghiệm thu.

## Lịch sử ghi nhận ngày 2026-11-23

Phần bên dưới được giữ để bảo toàn các kết quả cũ, kể cả FAILED; cổng 8090, số báo cáo và số test chỉ là thông tin của thời điểm đó. Báo cáo file đã được xóa, không tạo lại mục lục hay báo cáo Markdown mới.


> Các tham chiếu báo cáo bên dưới chỉ là lịch sử; tệp đã xóa. Kết quả hiện tại in terminal và được tóm tắt tại KE_HOACH_HOAN_THIEN.md.

> Đây là bản tổng kết lịch sử từ 2026-11-23, chưa phản ánh các cập nhật giao diện/danh mục/phiên làm việc mới. Hiện trạng và các việc còn lại được rà ngày 2026-11-28 trong KE_HOACH_HOAN_THIEN.md; không dùng cổng hoặc số test bên dưới làm trạng thái hiện tại.

Cập nhật 2026-11-23. Repository bắt đầu chỉ có Git; hiện có ba business service và frontend chạy ở **http://localhost:8090**. Đã lưu **43 báo cáo** riêng trong test-reports, gồm cả FAILED và NOT VERIFIED. Các lỗi cũ không bị sửa thành PASSED.

Regression gần nhất: **75 test pytest/Vitest đạt, 0 test thất bại sau các lần sửa**, cùng **4 tình huống recovery và 9 kiểm tra migration đạt**. Con số này không cộng các lần chạy lặp hoặc case thủ công. Báo cáo 30.md vẫn FAILED trong lịch sử; 38.md là phiên chạy lại sau sửa test isolation.

## Giai đoạn 1 — Hạ tầng

1. Trạng thái: đã triển khai và kiểm chứng local.
2. Chức năng: ba service, ba DB riêng, Alembic, Nginx, RS256, service token, healthcheck, bootstrap secrets.
3. File: docker-compose.yml, .env.example, services/common, Dockerfile và alembic của từng service, infrastructure/nginx.
4. Lệnh đã chạy: report.py với `docker compose up -d --build --wait`; test_stack.py infra.
5. Phiên tham chiếu gần nhất: 2; tổng lịch sử xem mục lục 43 báo cáo.
6. Báo cáo: 27.md, 39.md; lịch sử khởi tạo 1.md–8.md giữ nguyên.
7. Kết quả: 12 test hạ tầng đạt, deployment exit 0/healthy.
8. Lỗi đã sửa: cổng 8080 bị chiếm, proxy networking, container cũ, xung đột số báo cáo và mã hóa stdout.
9. Còn lại: TLS/IPN Internet chưa cấu hình; đây là bản local.
10. Tiếp theo: dùng cấu hình merchant khi nghiệm thu Sandbox.

## Giai đoạn 2 — Equipment

1. Trạng thái: đã triển khai và kiểm chứng REST/PostgreSQL.
2. Chức năng: loại/giá/unit, availability, phân bổ nguyên tử theo mã, hold, confirm/release, gia hạn, thay thế, custody, bảo trì/lịch sử.
3. File: services/equipment-service/app/models.py, main.py, alembic/schema_0001.sql và migration 0002.
4. Lệnh đã chạy: test_stack.py equipment và equipment-db.
5. Phiên tham chiếu: 2.
6. Báo cáo: 28.md, 29.md.
7. Kết quả: 12 API test + 4 DB test đạt; không skipped.
8. Lỗi đã sửa: tăng allocation group ID lên 100 ký tự cho ID dẫn xuất từ Saga.
9. Còn lại: lịch của unit hỏng/mất cần ADMIN xử lý thay thế; hệ thống chặn bàn giao, không tự thay loại/thiết bị.
10. Tiếp theo: giám sát lịch trong demo vận hành.

## Giai đoạn 3 — Rental và Booking Saga

1. Trạng thái: đã triển khai; xác minh thanh toán dùng IPN mô phỏng trong test project.
2. Chức năng: auth, ownership, policy thời gian, snapshot, Saga/outbox, retry, khóa theo order/operation, recovery.
3. File: services/rental-service/app/auth.py, routes.py, sagas.py, models.py; services/common/policy.py.
4. Lệnh đã chạy: test_stack.py sagas, recovery; pytest tests/unit.
5. Phiên tham chiếu: 3, dùng chung cho các giai đoạn 3–6.
6. Báo cáo: 32.md, 33.md, 35.md.
7. Kết quả: 5 luồng liên service, 4 tình huống recovery, 18 policy test đạt.
8. Lỗi đã sửa: hold ID quá dài; timeout không được kết luận thất bại; tính tiền bằng Decimal chính xác đến microsecond.
9. Còn lại: booking VNPAY thật chưa nghiệm thu do thiếu credentials.
10. Tiếp theo: chạy kịch bản merchant trong docs/workflows khi có cấu hình.

## Giai đoạn 4 — Payment

1. Trạng thái: code và mô phỏng đã kiểm chứng; **chưa hoàn thành nghiệm thu Sandbox thật**.
2. Chức năng: URL HMAC SHA512, kiểm tra IPN/amount/merchant, chống trùng, event bền vững, surplus refund, refund/reconciliation.
3. File: services/payment-service/app/gateway.py, main.py, models.py.
4. Lệnh đã chạy: test_stack.py gateway; pip_audit; dependency upgrades.
5. Phiên tham chiếu: 4 cho regression/audit; lịch sử thất bại 30.md được giữ.
6. Báo cáo: 22.md, 23.md, 30.md, 38.md.
7. Kết quả: 38.md đạt 10/10; audit 23.md không còn lỗ hổng được báo cáo.
8. Lỗi đã sửa: snapshot UNKNOWN được flush trước remote call; test đếm đúng payment và xử lý khóa trong transaction rollback.
9. Còn lại: merchant credentials, IPN HTTPS, giao dịch/refund thật. UNKNOWN không được tự đổi thành REFUNDED.
10. Tiếp theo: nghiệm thu Sandbox ngoài môi trường test mô phỏng.

## Giai đoạn 5 — Nghiệp vụ sau đặt thuê

1. Trạng thái: luồng ứng dụng đã triển khai; xác minh ngân hàng còn phụ thuộc giai đoạn 4.
2. Chức năng: gia hạn toàn bộ, hủy, nghĩa vụ hoàn tiền, bàn giao, thay cùng loại, điều chỉnh hạn trả, trả toàn bộ.
3. File: rental routes/sagas, equipment internal routes, frontend/src/rentals.tsx.
4. Lệnh đã chạy: test_stack.py equipment, sagas, recovery.
5. Phiên tham chiếu: 3, chia sẻ với giai đoạn 2–6.
6. Báo cáo: 28.md, 32.md, 33.md.
7. Kết quả: các nhóm 12/12, 5/5, 4/4 đạt; không cộng thành case mới ngoài tổng chung.
8. Lỗi đã sửa: tuần tự hóa worker theo order, bảo vệ hủy/bàn giao và hai admin trả đồng thời, chặn unit còn ở khách.
9. Còn lại: refund merchant thật chưa được xác minh; trạng thái hủy và hoàn tiền tách biệt.
10. Tiếp theo: demo ADMIN theo kịch bản; không ép trạng thái tiền.

## Giai đoạn 6 — Công nợ và chứng từ

1. Trạng thái: đã kiểm chứng logic với DB thật và payment callback mô phỏng.
2. Chức năng: phí quá hạn, bồi thường snapshot, ảnh private/hash, payment batch độc quyền, receipt bất biến/PDF.
3. File: rental models/routes/sagas, migration 0002, frontend debts/receipts.
4. Lệnh đã chạy: test_stack.py rental-db, sagas; pytest tests/unit.
5. Phiên tham chiếu: 3.
6. Báo cáo: 31.md, 32.md, 35.md.
7. Kết quả: 3 DB test, 5 luồng dùng chung, 18 policy test đạt; PDF không đổi snapshot.
8. Lỗi đã sửa: ngăn ảnh trùng nội dung, batch thất bại/hết hạn được giải phóng, không dùng float khi tính tiền backend.
9. Còn lại: thanh toán công nợ thật qua VNPAY chưa nghiệm thu.
10. Tiếp theo: nghiệm thu các khoản thu với merchant và chứng từ liên quan.

## Giai đoạn 7 — Frontend

1. Trạng thái: build và unit đạt; đã kiểm tra browser danh mục/giỏ/responsive/availability.
2. Chức năng: CUSTOMER và ADMIN, API thật, role guard, catalogue, cart, orders, inventory, schedule, returns/evidence, debts, receipts, finance.
3. File: frontend/src/{App,catalog,rentals,admin,components,context,api}, styles.css; package-lock.json.
4. Lệnh đã chạy: npm test, npm run build, npm audit qua report.py; CUA browser retest.
5. Phiên tham chiếu gần nhất: 4.
6. Báo cáo: 36.md, 37.md, 40.md, 42.md; audit 19.md.
7. Kết quả: 9 React test đạt, build đạt; browser 42.md đạt 6/6 trong phạm vi chọn lịch/availability.
8. Lỗi đã sửa: dependency Vitest; native input event chưa cập nhật lịch trong phiên 40.md, đã đạt lại ở 42.md.
9. Còn lại: chưa chạy E2E browser toàn bộ giao dịch/ADMIN; không dùng API tests để tuyên bố browser E2E đã đạt.
10. Tiếp theo: nghiệm thu browser toàn trình sau khi có Sandbox credentials; có thể dùng bản local để xem/demo các màn hình.

## Giai đoạn 8 — Regression và bàn giao

1. Trạng thái: phần độc lập đã kiểm chứng; **chưa tuyên bố toàn bộ đồ án hoàn thành** vì các giới hạn trên.
2. Chức năng: runner tuần tự, 43 báo cáo bất biến, mục lục, ma trận 30 tình huống, tài liệu chạy/backup/demo.
3. File: infrastructure/scripts/report.py, test_stack.py, verify_regression.py; tests; docs; README.md.
4. Lệnh đã chạy: verify_regression.py, gateway chạy lại, security pytest, deployment cuối 39.md.
5. Tổng số phiên lưu: 43, gồm cả phiên thất bại/chưa xác minh và kiểm thử thủ công.
6. Báo cáo: test-reports/1.md–43.md và README mục lục.
7. Kết quả mới nhất: 75 pytest/Vitest pass; 13 recovery/migration checks pass; build pass; các lỗi cũ đã có báo cáo sửa/chạy lại tương ứng.
8. Lỗi đã sửa: xem docs/testing/README.md; không reset DB hoặc sửa báo cáo thất bại thành đạt.
9. Còn lại: VNPAY thật và browser E2E đầy đủ cần nghiệm thu; cảnh báo deprecation thư viện còn trong log nhưng các test hiện tại đạt.
10. Tiếp theo: nhập credentials trong .env, cấu hình IPN public và chạy giao dịch/refund thực theo README.
