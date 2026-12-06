# Nghiệp vụ và kịch bản demo

## Đặt thuê và hủy

```mermaid
sequenceDiagram
 Customer->>Rental: Đặt thuê + địa chỉ + quote + operation_id
 Rental->>Rental: RESERVING + Saga/outbox
 Rental->>Equipment: POST /internal/reservations
 Equipment->>Equipment: Khóa unit, kiểm lịch, CONFIRMED (không TTL)
 Equipment-->>Rental: Allocation + snapshot giá/danh mục
 Rental->>Rental: CONFIRMED chờ bàn giao
 Customer->>Rental: Hủy trước bàn giao
 Rental->>Equipment: Release toàn bộ lịch (idempotent)
 Rental->>Rental: CANCELLED
```

Không ghi doanh thu khi đặt/hủy. Không phí hủy/hoàn tiền. Giữ thời gian cửa hàng 08:00–21:30, phút 00/30, đặt trước ít nhất 60 phút, thuê tối thiểu 24 giờ, chu kỳ giá 24 giờ làm tròn lên, giá chốt khi đặt.

## Bàn giao và ghi doanh thu

```mermaid
sequenceDiagram
 Admin->>Rental: Kiểm đủ mã unit và xác nhận bàn giao
 Rental->>Equipment: Handover(operation_id)
 Equipment->>Equipment: Kiểm custody + lịch, commit physical handover
 Equipment-->>Rental: Kết quả bền vững + actual_at
 Rental->>Rental: Commit HANDED_OVER + biên bản + revenue obligation
 Rental-->>Admin: Bàn giao hoàn tất
 Rental->>Revenue: HANDOVER event / RENTAL + SHIPPING lines
 Revenue->>Revenue: Chống trùng + commit fact
 Revenue-->>Rental: Accepted (replay trả cùng kết quả)
```

ADMIN được điều chỉnh hạn trả tại bước bàn giao nếu còn lịch; không đổi tiền thuê đã chốt, không tự dời hạn khi giao muộn. Sau bàn giao không có API gia hạn.

## Trả, quá hạn và hỏng/mất

```mermaid
sequenceDiagram
 Admin->>Rental: Toàn bộ unit + tình trạng + bằng chứng
 Rental->>Rental: Kiểm quyền, đủ unit, 2 ảnh khác nội dung cho từng hỏng/mất
 Rental->>Equipment: Return(operation_id)
 Equipment->>Equipment: Kết thúc custody, cập nhật tình trạng, chốt bồi thường
 Equipment-->>Rental: Charges + actual_at đã commit
 Rental->>Rental: Chốt phí, RETURNED + biên bản + revenue obligation
 Rental-->>Admin: Trả hoàn tất
 Rental->>Revenue: RETURN event / OVERDUE + COMPENSATION
 Revenue->>Revenue: Lưu một lần và thống kê
```

Phí quá hạn = ceil(max(0, giờ quá hạn − 2)) × tổng giá/ngày đã chốt / 24; làm tròn VND half-up. Thời điểm dừng là lúc hoàn tất trả vật lý thành công, không phải thời điểm HTTP tiếp nhận. Retry lấy cùng actual_at đã lưu tại Equipment. Bồi thường theo mức sản phẩm tại thời điểm trả, snapshot trong biên bản; hỏng/mất không được cấp phát tiếp. Ảnh private tối đa 5 MB, kiểm nội dung thật, tối thiểu hai nội dung khác nhau mỗi unit.

Nếu Revenue tắt: bàn giao/trả vẫn hoàn tất, nghĩa vụ còn PENDING; bật lại sẽ sync. Không yêu cầu nhân viên bấm lại. Phí từng sản phẩm phân bổ bằng số nguyên và phần dư lớn nhất, tổng đúng phí toàn đơn. Không lặp tổng đơn trên mỗi sản phẩm.

## Trình diễn

1. CUSTOMER chọn danh mục/sản phẩm, chọn lịch tại giỏ, đặt thành công không thanh toán trước.
2. Hủy một đơn trước bàn giao; lịch được giải phóng, báo cáo không tăng.
3. ADMIN bàn giao đơn khác (hiện tạm cho phép trước giờ nhận để kiểm thử); xem biên bản và RENTAL trong Quản lý doanh thu.
4. Trả đúng hạn hoặc trong hai giờ miễn phí; không có OVERDUE.
5. Đơn quá hạn: xem phí dự kiến, ADMIN trả để chốt phí chính thức.
6. Trả hỏng/mất với hai ảnh/unit, xem tình trạng và bồi thường riêng.
7. Tạo đơn mới độc lập: đơn cũ không đóng, không đổi hạn/phí. Unit chưa trả không thể bàn giao lại.
8. Tắt Revenue trong bộ test, bàn giao/trả, restart Rental rồi bật Revenue; xem queue thoát pending không trùng.
9. ADMIN lọc ngày/tháng/quý/năm, danh mục, top số thiết bị thuê/doanh thu và xuất Excel.

Time travel và tài khoản giả chỉ được dùng trong Compose test có TEST_MODE. Không đổi ngày đơn thật để demo. Thanh toán trực tiếp bên ngoài; hệ thống không xác nhận tiền thực thu.

## Giao hàng cố định và địa chỉ

Đơn mới bắt buộc có địa chỉ giao hàng đầy đủ. Phí giao hàng 30.000 đ/đơn, không miễn phí và không tăng theo ngày thuê hoặc số lượng. Tổng khi đặt = tiền thuê + phí giao hàng. Phí được chốt vào đơn ở backend và ghi nhận một lần cùng tiền thuê khi bàn giao; hủy trước bàn giao không tạo doanh thu. Nhận trả không tính lại phí ship. Phí quá hạn chỉ dựa trên tiền thuê mỗi ngày, không bao gồm ship.

Địa chỉ hiển thị cho chủ đơn và admin, có trong dữ liệu doanh thu/Excel. Phân bổ phí giao hàng trong báo cáo theo tỷ trọng sản phẩm giúp lọc danh mục đúng tổng, không tăng số lượt thuê và không trộn ship vào top doanh thu cho thuê. Dữ liệu lịch sử trước migration giữ nguyên (địa chỉ null/phí 0); không tự sửa phí của đơn cũ.

Menu admin ưu tiên Tổng quan, đơn thuê, khách hàng, danh mục, thiết bị/bảng giá, lịch thuê và doanh thu. Thao tác hệ thống và Sức khỏe hệ thống nằm cuối, ngăn cách bằng đường kẻ.

Lịch giỏ thuê tự sửa bản nháp hết hạn theo giờ Việt Nam: lấy hiện tại + 60 phút rồi làm tròn lên mốc 00/30 trong 08:00–21:30. Hết giờ nhận trong ngày thì chuyển 08:00 ngày sau. Ngày/giờ trước giới hạn bị vô hiệu hóa. Giờ trả tối thiểu bằng giờ nhận + 24 tiếng; đổi giờ nhận sẽ đẩy giờ trả nếu cần. Giỏ cập nhật giới hạn mỗi 15 giây và khi quay lại cửa sổ; khoảng tương lai còn hợp lệ và địa chỉ vẫn được giữ. Backend kiểm lại lead time và tối thiểu 24 giờ khi báo giá/đặt đơn.

Danh mục hiển thị stock_count: số unit đang hoạt động, NORMAL và chưa bàn giao cho khách (custody_order rỗng). Không dùng lịch trong giỏ hay availability theo khoảng ngày để hiển thị tồn kho. Đơn đặt trước trong tương lai không làm giảm tồn vật lý; khi đặt thuê vẫn phải kiểm tra lịch/cấp phát để tránh trùng thiết bị.

Tạm thời từ 06/12/2026: ADMIN có thể bàn giao ngay khi đơn CONFIRMED, không phải đợi giờ nhận. Ngày nhận/trả và giá khách đã đặt giữ nguyên; handover_at và doanh thu dùng thời điểm bàn giao thực. Equipment mở đầu lịch giữ thiết bị từ thời điểm giao sớm, vẫn từ chối nếu xung đột một lịch thuê trước đó hoặc thiết bị đang ở khách. Kiểm tra giờ đặt trước và thuê tối thiểu ở lúc tạo đơn không thay đổi.
