# Ma trận kiểm thử

> Các tham chiếu báo cáo bên dưới chỉ là lịch sử; tệp đã xóa. Kết quả hiện tại in terminal và được tóm tắt tại KE_HOACH_HOAN_THIEN.md.

> Cập nhật theo yêu cầu người dùng: đã xóa các tệp báo cáo và ngừng tạo báo cáo file. Các số báo cáo bên dưới chỉ là ghi chú lịch sử; kết quả kiểm thử mới chỉ in trong terminal.

Lệnh hiện tại: `python infrastructure/scripts/verify_regression.py` sau khi khởi động test stack; browser thật chạy `npx --prefix frontend playwright test --config frontend/playwright.config.ts`. Kết quả in terminal; không tạo báo cáo Markdown mới. Số liệu nghiệm thu được ghi đúng lần chạy tại checklist, không cộng các lần chạy lặp thành số case duy nhất.

Browser chạy qua frontend/Nginx/REST/PostgreSQL thật ở 1920×1080, 1366×768, 768×1024, 390×844. Fault injection chỉ áp dụng tình huống mạng/HTTP có chủ ý; các thao tác bình thường dùng API thật. Time travel và signed callback chỉ nằm trong tests, yêu cầu TESTONLY. `backup/rehearsal.py` khôi phục DB/ảnh và Saga đang chờ vào project mới. `load_test.py` đo tải test gateway, không gửi tải ra ngoài. Xem docs/operations.md để vận hành.

| # đề bài | Tình huống | Bằng chứng mã kiểm thử |
|---|---|---|
| 1 | Đặt trước dưới 60 phút | tests/unit/test_policy.py |
| 2 | Sai mốc 30 phút | tests/unit/test_policy.py |
| 3 | Ngoài giờ | tests/unit/test_policy.py |
| 4 | Hai khách tranh unit cuối | integration/test_equipment.py: last_unit_race |
| 5 | Nhiều loại thiếu một loại | integration/test_equipment.py: multiple_types_atomic_rollback |
| 6 | Hold hết hạn | equipment/test_database.py: expiration_releases_all_units_atomically |
| 7 | Trả tiền sau hold expiry | recovery_host.py + recovery_steps.py: late-refund |
| 8 | IPN lặp | payment/test_gateway.py: duplicate_ipn_exactly_once |
| 9 | Rental tắt sau payment | recovery_host.py: stop rental, signed IPN, start, confirmed |
| 10 | Hủy và bàn giao đồng thời | integration/test_sagas.py: cancel_handover_race |
| 11 | Gia hạn xung đột một unit | integration/test_equipment.py: extension_conflict_preserves_old_schedule |
| 12 | Yêu cầu trước hạn trả, thanh toán sau hạn | integration/test_sagas.py: extension_requested_before_due_can_finish_after_due |
| 13 | Trả sớm không hoàn | integration/test_sagas.py: early_return_no_refund_and_two_admins |
| 14 | Quá hạn trong/ngoài hai giờ | unit/test_policy.py: late_fee_grace_and_hour_rounding |
| 15 | Thiếu bằng chứng hỏng/mất | integration/test_sagas.py: return_evidence_debt_block_and_payment_batch_race |
| 16 | Hai admin trả cùng đơn | integration/test_sagas.py: early_return_no_refund_and_two_admins |
| 17 | Thay cùng loại | integration/test_equipment.py: replacement_same_type_and_custody_guard |
| 18 | Bàn giao điều chỉnh hạn trả | integration/test_equipment.py: handover_adjusts_due_date_when_no_conflict + handover_adjustment_conflict |
| 19 | Unit mất có lịch tương lai | integration/test_equipment.py: lost_unit_blocks_future_handover_until_replacement |
| 20 | Công nợ chặn đơn mới | integration/test_sagas.py: return_evidence_debt_block_and_payment_batch_race |
| 21 | Tranh cùng nghĩa vụ tài chính | integration/test_sagas.py: return_evidence_debt_block_and_payment_batch_race |
| 22 | Hoàn thủ công không tự gọi gateway/hoàn tất | payment/test_gateway.py: manual_refund_never_sends_gateway_refund_or_autocompletes; manual_refunds kiểm tra lost-response/idempotency |
| 23 | Restart giữa Saga | recovery_host.py: failed Equipment REST + restart Rental |
| 24 | Snapshot giá | integration/test_sagas.py: booking_snapshot_and_customer_redaction |
| 25 | Không lộ mã/UUID vật lý | integration/test_equipment.py + integration/test_sagas.py |
| 26 | PDF không đổi snapshot | integration/test_sagas.py + rental/test_persistence.py DB trigger |
| 27 | Unit đang ở khách | integration/test_equipment.py: replacement_same_type_and_custody_guard |
| 28 | Ngừng unit có lịch tương lai | integration/test_equipment.py: maintenance_rejects_future_reservation |
| 29 | Thu tiền thừa | payment/test_gateway.py: distinct_duplicate_charge_creates_surplus_refund |
| 30 | Lỗi mạng giữa service | recovery_host.py: Equipment stopped, retries, recovery |

## Kết quả kiểm chứng local 2026-11-30

95 backend/policy/security và 66 frontend đạt; browser 40/40, 10 kịch bản trên mỗi viewport; recovery 4/4 và migration 9/9. Tổng 201 case duy nhất, không cộng các case API Equipment chạy lại trong bài hai worker. Runner hồi quy đầu có 1 lỗi precondition gia hạn; sau khi chờ Saga cũ kết thúc qua API, nhóm hai worker chạy lại 15/15 đạt, các nhóm khác và build đạt. Không đổi lịch sử runner exit 1 thành một lượt xanh. Lỗi frontend ngăn trả sau khi khôi phục bàn giao đã được sửa và kiểm tra trên cả bốn viewport. Production TLS/deploy/rollback và restore dữ liệu/ảnh được kiểm tra ở các project riêng; chưa có bằng chứng Actions từ xa hoặc server công khai.

## Cách diễn giải

- Unit time/money tests dùng clock có kiểm soát và Decimal. Các test time travel trong luồng thuê chỉ cập nhật DB do Rental sở hữu để không phải chờ nhiều ngày; không thay business API bằng mock.
- Test concurrency dùng nhiều request HTTPX đồng thời và PostgreSQL thật.
- Payment test dùng TestClient + PostgreSQL transaction rollback, test secret ngẫu nhiên, signed IPN mô phỏng. Timeout test thay gateway transport bằng exception có kiểm soát. Đây không phải giao dịch VNPAY thật.
- Recovery test thực sự stop/start container trong Docker project riêng. Giữ nguyên volume, operation ID và outbox giữa restart.
- Frontend Vitest/RTL kiểm tra route guard, form, API errors và status; fetch stub chỉ tồn tại trong test frontend. Kiểm chứng giao diện qua trình duyệt dùng Playwright E2E, ghi kết quả tại checklist.
- `migration_host.py` gọi kiểm tra trong từng service để không đọc DB của service khác, kiểm tra migration replay và schema drift.

## Nhật ký xử lý lỗi đáng chú ý

- 2.md: Vitest dependency audit thất bại; nâng phiên bản, 19.md quét lại đạt.
- 3.md: hai phiên kiểm thử cùng cấp số báo cáo khi bắt đầu, mất log startup lần đầu; không kết luận PASSED. Đã chuyển cấp số sau lệnh và chạy các phiên tuần tự.
- 4.md: Compose exit 0 nhưng chưa đủ bằng chứng Nginx tiếp tục hoạt động; 5.md phát hiện proxy chưa truy cập được.
- 5.md: bản container Rental cũ và proxy chưa vào mạng. Log pytest có repr config; đã loại giá trị credential khỏi báo cáo và xoay internal token ngay. Chỉ redaction bảo mật, giữ nguyên kết quả FAILED.
- 6.md: cổng 8080 thuộc dự án Docker khác; chuyển sang 8090, không dừng hoặc sửa dự án đó. 7–8.md kiểm chứng lại.
- 14.md: test luồng đầy đủ bị lỗi ID hold quá dài; dừng phiên sau ba case FAILED để sửa migration. 15–16.md chạy lại đạt.
- 22.md: Python dependency audit phát hiện phiên bản cũ; 23.md sau nâng cấp không còn lỗ hổng được báo cáo. Bộ regression được chạy lại sau rebuild.
- 30.md: ba test Payment đếm cả giao dịch từ những phiên cũ; test refund timeout bị advisory lock của transaction rollback bên ngoài chặn. Sửa test lọc theo payment_id và dùng cùng kết nối PostgreSQL cho khóa của harness, không xóa database và không thay nghiệp vụ refund. 38.md chạy lại đạt 10/10.
- 27–38.md: regression trên dependency đã vá: hạ tầng 12, Equipment API 12, Equipment DB 4, Payment 10, Rental DB 3, Saga 5, policy 18, React 9 đều đạt; recovery đạt 4 tình huống, migration đạt 9 kiểm tra. Không cộng các lần chạy lặp vào số case duy nhất.
- 40.md ghi nhận browser session trước bản sửa datetime có một bước chưa xác minh; 42.md chạy lại sau sửa đạt 6/6 cho giỏ, native datetime và availability thật. 41.md đạt hai kiểm tra Git không theo dõi secrets. Tổng regression tự động là 75 case pytest/Vitest, ngoài 13 kiểm tra recovery/migration.
- 43.md kiểm tra 42 báo cáo trước đó: số liên tiếp, đủ 10 mục, có mục lục và không chứa các secret đang cấu hình. Báo cáo kiểm tra mới được nối thêm sau khi lệnh kết thúc.

## Chưa thể nghiệm thu

Thanh toán Sandbox/IPN/đối soát thật đang tạm hoãn. Theo yêu cầu 02/12/2026 không còn nghiệm thu VNPAY Refund API; hoàn tiền mới là thủ công. `manual_refund_host.py`, `manual_migration_host.py`, `integration/test_manual_cancellation.py` và browser `manual-refunds.spec.ts` kiểm tra luồng mới với dữ liệu TESTONLY; không chứng minh tiền đã chuyển qua ngân hàng. Kết quả mới ghi terminal/checklist, các số báo cáo phía trên là lịch sử.
