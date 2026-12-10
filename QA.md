# Bộ Câu Hỏi & Trả Lời Bảo Vệ Đồ Án SOA — Echo Rent

## Phần 1. Đáp ứng các yêu cầu chung của đề bài SOA

1. **Công nghệ & Ngôn ngữ lập trình**:
   - **Backend**: Python 3.12 + **FastAPI** (REST/HTTP JSON, tự sinh tài liệu OpenAPI/Swagger).
   - **Frontend**: **React + TypeScript (Vite)**.
   - **Cơ sở dữ liệu**: **PostgreSQL 16** (3 máy chủ DB tách biệt theo từng dịch vụ).
   - **API Gateway & Hạ tầng**: **Nginx** + **Docker Compose**.
   - **Bảo mật**: **JWT RS256** (ký bất đối xứng) cho người dùng; `X-Service-Token` cho REST nội bộ; **HMAC** ký báo giá giỏ hàng (`quote_token`).

2. **3 dịch vụ nghiệp vụ chạy tiến trình riêng, cổng riêng & DB riêng trên máy cá nhân**:
   - **Rental Service (Dịch vụ Cho thuê)**: cổng **`8001`**, DB riêng **`rental_db`**.
   - **Equipment Service (Dịch vụ Thiết bị)**: cổng **`8002`**, DB riêng **`equipment_db`**.
   - **Revenue Service (Dịch vụ Doanh thu)**: cổng **`8003`**, DB riêng **`revenue_db`**.
   - **Nginx API Gateway + Giao diện Web**: cổng **`8080`** (`http://localhost:8080`).
   - Tuyệt đối không truy vấn chéo DB; mọi truy cập liên dịch vụ đều đi qua REST API nội bộ đã công bố.

3. **Phối hợp cả 3 dịch vụ & Tái sử dụng dịch vụ**:
   - **Quy trình phối hợp cả 3 dịch vụ**: **Bàn giao thiết bị** và **Trả thiết bị** (`Rental → Equipment → Revenue`).
   - **Dịch vụ được tái sử dụng trong ≥ 2 quy trình**:
     - `Equipment Service` được dùng trong **5 quy trình**: đặt thuê, hủy đơn, thay thiết bị, bàn giao, trả thiết bị.
     - `Revenue Service` được dùng trong **2 quy trình**: bàn giao (`HANDOVER`) và trả thiết bị (`RETURN`).

4. **Giao diện, Bộ API kiểm tra, Lưu trữ dữ liệu & Đăng nhập**:
   - Giao diện web React đầy đủ cho **Khách hàng (`CUSTOMER`)** và **Quản trị viên (`ADMIN`)**, phân quyền bằng JWT RS256, kiểm quyền tại từng API.
   - 3 trang **Swagger UI / OpenAPI** kiểm tra trực tiếp:
     - `http://localhost:8080/api/rental/docs`
     - `http://localhost:8080/api/equipment/docs`
     - `http://localhost:8080/api/revenue/docs`
   - Dữ liệu lưu bền vững trên 3 PostgreSQL DB để đối chiếu trước và sau xử lý.

5. **Giải quyết đủ 4/4 tình huống đặc thù & trạng thái chưa rõ**:
   - **Yêu cầu đồng thời (tranh 1 thiết bị cuối)**: Khóa dòng `SELECT ... FOR UPDATE` kết hợp ràng buộc PostgreSQL GiST `no_unit_overlap` → 2 người cùng đặt 1 unit cuối chỉ có đúng 1 người `CONFIRMED`, người còn lại nhận `409 → FAILED`.
   - **Yêu cầu lặp (Idempotency)**: `operation_id` / `source_id` + `fingerprint` SHA-256 + `pg_advisory_lock` → gửi lại cùng thao tác trả về kết quả cũ, không tạo đơn trùng, không giữ kho trùng, không ghi doanh thu trùng.
   - **Lỗi giữa quy trình (Phục hồi & Xử lý bù)**: Mô hình **Saga + Outbox** tại `Rental Service`, tách giao dịch DB khỏi lệnh gọi HTTP; nếu `Revenue` tạm tắt sau khi bàn giao/trả đã xong, nghiệp vụ vật lý không bị hủy, nghĩa vụ `REVENUE_SYNC` nằm ở Outbox và worker tự retry backoff cho đến khi đồng bộ thành công.
   - **Hủy hoặc thay đổi theo trạng thái**: Hủy đơn trước bàn giao (`CONFIRMED → CANCELLED`, giải phóng lịch), thay thiết bị cùng loại, điều chỉnh hạn trả miễn phí khi bàn giao; chặn hủy khi đã bàn giao.
   - **Chậm phản hồi / Trạng thái chưa rõ**: Thao tác ghi trả về `202 Accepted` kèm `operation_id`. Khi mất phản hồi mạng, giao diện (`intents.ts`, `intent-recovery.tsx`) lưu `operation_id` và cho phép tra cứu trạng thái thật qua `GET /api/rental/operations/{id}` trước khi gửi lại. Có thể mô phỏng gián đoạn trực tiếp bằng `docker compose stop revenue` rồi `docker compose start revenue` để kiểm chứng Outbox tự phục hồi.

---

## Phần 2. Trả lời 4 câu hỏi trọng tâm (gắn với dự án Echo Rent)

### 1. Website Echo Rent thực sự hoạt động ra sao?
Người dùng mở trình duyệt tại `http://localhost:8080`. Ứng dụng React chạy trên trình duyệt không tự kết nối database mà gửi mọi yêu cầu HTTP/JSON tới **Nginx API Gateway (`8080`)**. Gateway định tuyến theo tiền tố đường dẫn (`/api/auth`, `/api/rental`, `/api/equipment`, `/api/revenue`) tới đúng một trong 3 dịch vụ FastAPI (`8001`, `8002`, `8003`). Dịch vụ xử lý nghiệp vụ trên DB PostgreSQL riêng rồi trả dữ liệu JSON về cho React hiển thị.

### 2. Các dịch vụ phối hợp xử lý một đơn hàng (`ER-1`, `ER-2`...) thế nào?
- **Bước 1 — Báo giá & Đặt thuê**: Trình duyệt gọi **Equipment** (`POST /api/equipment/cart/quote`) kiểm tra tồn kho/lịch và ký HMAC `quote_token` (gồm tiền thuê + 30.000 đ phí ship) → gửi **Rental** (`POST /api/rental/rentals`, trả `202` + `order_id` dạng `ER-...` & `operation_id`) → Saga Worker của **Rental** gọi **Equipment** (`POST /internal/reservations`) khóa unit vật lý → đơn chuyển **`CONFIRMED`**.
- **Bước 2 — Bàn giao**: Quản trị viên tích đối chiếu đủ mã unit → **Rental** gọi **Equipment** (`POST /internal/orders/{id}/handover`) gắn custody → trong cùng 1 transaction, **Rental** lưu `HANDED_OVER`, tạo Biên bản bàn giao và đẩy nghĩa vụ vào Outbox → Worker gửi **Revenue** (`POST /internal/events`, stage `HANDOVER`) ghi nhận `RENTAL` + `SHIPPING` vào ngày bàn giao.
- **Bước 3 — Trả thiết bị**: Quản trị viên chọn tình trạng từng unit (nếu hỏng/mất bắt buộc upload ≥ 2 ảnh khác nội dung) → **Rental** gọi **Equipment** (`POST /internal/orders/{id}/return`) kết thúc custody và chốt bồi thường → **Rental** tính phí quá hạn (miễn 2 giờ đầu), lưu `RETURNED` + Biên bản + Outbox → Worker gửi **Revenue** (`POST /internal/events`, stage `RETURN`) ghi nhận `OVERDUE` + `COMPENSATION` vào ngày trả.

### 3. Điều gì xảy ra khi một dịch vụ gặp lỗi?
- **Lỗi nghiệp vụ (`400/404/409/422`)** (ví dụ: hết thiết bị, xung đột lịch, thiếu ảnh): `sagas.py` dừng ngay (`fail()`), chuyển trạng thái đơn phù hợp và báo lỗi rõ ràng về giao diện, không thử lại vô ích.
- **Lỗi kết nối hoặc dịch vụ tạm sập (`5xx` hoặc timeout `8s`)**:
  - Khi **Revenue Service** tắt: Khách vẫn đặt/hủy, Admin vẫn bàn giao/trả bình thường; sự kiện `REVENUE_SYNC` giữ ở trạng thái `PENDING` trên trang **Thao tác hệ thống**, worker tự thử lại theo cấp số nhân (backoff) và đồng bộ đủ không trùng khi `Revenue` bật lại.
  - Khi **Equipment Service** tạm gián đoạn: Thao tác nằm hàng đợi `PENDING` để tự nối lại bằng đúng `operation_id`, tránh mất dữ liệu; trang **Sức khỏe hệ thống** báo cảnh báo `critical` cho riêng dịch vụ gặp sự cố.

### 4. Phân tích trách nhiệm từng dịch vụ
- **Rental Service (`8001` · `rental_db`)**: Tài khoản & xác thực JWT RS256, quản lý khách hàng, đơn thuê (`ER-...`), biên bản, ảnh bằng chứng hỏng/mất, điều phối Saga/Outbox và trang Sức khỏe hệ thống.
- **Equipment Service (`8002` · `equipment_db`)**: Danh mục, sản phẩm (kể cả sản phẩm ngưng hoạt động), ảnh sản phẩm, unit vật lý, báo giá giỏ ký HMAC, lịch thuê (chống trùng lịch GiST) và kiểm soát custody.
- **Revenue Service (`8003` · `revenue_db`)**: Sổ doanh thu bất biến (trigger cấm sửa/xóa), chống ghi trùng theo `source_id` + `(order_id, stage)` + `fingerprint`, tổng hợp báo cáo ngày/tháng/quý/năm theo múi giờ `Asia/Ho_Chi_Minh`, Top 10 sản phẩm và xuất Excel `.xlsx`.
- **Nginx API Gateway (`8080`)**: Điểm vào duy nhất, reverse proxy, rate-limit đăng nhập/đăng ký, gắn `X-Request-ID`, chặn `404` toàn bộ `/internal/`.

---

## Phần 3. Câu hỏi về JSON khi thay `/1` bằng `/2`

Ví dụ trực tiếp trên Echo Rent: đổi `GET /api/rental/rentals/ER-1` thành `GET /api/rental/rentals/ER-2` (hoặc `GET /api/equipment/catalog/<id_1>` thành `/<id_2>`):

- **Dữ liệu trả về khác nhau vì sao?**
  Vì phần cuối URL (`ER-1` / `ER-2` hoặc `type_id`) là **mã định danh (ID) của từng tài nguyên riêng biệt** trong đường dẫn REST. Khi đổi tham số này, dịch vụ truy vấn sang một bản ghi khác trong PostgreSQL có thông tin, thiết bị, giá tiền và trạng thái khác nhau.
- **Ai xử lý yêu cầu này?**
  Trình duyệt gửi tới **Nginx Gateway (`8080`)** → Gateway bỏ tiền tố `/api/rental` (hoặc `/api/equipment`) và chuyển tiếp sang **Rental Service (`8001`)** (hoặc **Equipment Service (`8002`)**) → dịch vụ kiểm tra quyền/tồn tại, đọc đúng bản ghi trong DB riêng rồi trả JSON về.
- **Client nhận được những gì?**
  1. **Mã HTTP**: `200 OK` (tìm thấy và có quyền), `404 Not Found` (không tồn tại), `401 Unauthorized` (chưa đăng nhập), `403 Forbidden` (không đủ quyền xem đơn của người khác).
  2. **Headers**: `Content-Type: application/json`, `Cache-Control: no-store`, `X-Request-ID`.
  3. **Body JSON**: đối tượng JSON chứa đầy đủ thông tin của đúng đơn hàng/sản phẩm tương ứng (`id`, `status`, `total`, `shipping_fee`, `delivery_address`, `items`, ...).

---

## Phần 4. Luồng xem thiết bị & thuê thiết bị — Bằng chứng Network (GET / POST)

### Cách demo (mở `http://localhost:8080`, nhấn **F12 → Network → lọc Fetch/XHR**)
- **Luồng xem thiết bị**: Mở trang Khám phá thiết bị, chọn danh mục hoặc gõ tìm kiếm (ví dụ `"loa"`), bấm vào 1 sản phẩm để xem chi tiết.
- **Luồng thuê thiết bị**: Đăng nhập Khách hàng → thêm sản phẩm vào giỏ → mở **Giỏ thuê** → chọn lịch nhận/trả & chọn 1 trong 14 phường Hà Nội + nhập số nhà/tên phố → bấm **Xác nhận đặt thuê**.

### Cặp yêu cầu GET / POST tiêu biểu trong Network

| Nghiệp vụ | Phương thức | URL | Mã HTTP | Kết quả JSON nhận được |
|---|---|---|---|---|
| **Xem thiết bị** | **`GET`** | `http://localhost:8080/api/equipment/catalog?page=1&page_size=20` | **`200 OK`** | `{ items: [...], total, page, page_size, total_pages }` từ `Equipment Service` |
| *(Báo giá trước khi đặt)* | `POST` | `http://localhost:8080/api/equipment/cart/quote` | `200 OK` | `{ valid: true, rental_total, shipping_fee: 30000, total, quote_token }` từ `Equipment Service` |
| **Tạo đơn thuê** | **`POST`** | `http://localhost:8080/api/rental/rentals` | **`202 Accepted`** | `{ operation_id, order_id: "ER-...", state: "PENDING", kind: "BOOKING" }` từ `Rental Service` |

---

## Phần 5. Chứng minh SOA & Hợp đồng API (kèm trích dẫn code thật)

### 1. Chứng minh SOA
- **3 DB riêng & 3 cổng riêng** (`docker-compose.yml` & `docker-compose.override.yml`):
```yaml
rental:    DATABASE_URL=...rental-db:5432/rental_db       # 127.0.0.1:8001 -> 8001
equipment: DATABASE_URL=...equipment-db:5432/equipment_db # 127.0.0.1:8002 -> 8002
revenue:   DATABASE_URL=...revenue-db:5432/revenue_db     # 127.0.0.1:8003 -> 8003
```
- **API Gateway chặn `/internal/`** (`infrastructure/nginx/default.conf`):
```nginx
location ^~ /api/rental/internal/    { return 404; }
location ^~ /api/equipment/internal/ { return 404; }
location ^~ /api/revenue/internal/   { return 404; }
location /api/rental/    { rewrite ^/api/rental/(.*)$ /$1 break;    proxy_pass $rental; }
location /api/equipment/ { rewrite ^/api/equipment/(.*)$ /$1 break; proxy_pass $equipment; }
location /api/revenue/   { rewrite ^/api/revenue/(.*)$ /$1 break;   proxy_pass $revenue; }
```
- **Giao tiếp REST nội bộ có timeout 8s, token & mã truy vết** (`services/common/http.py`):
```python
def call(service: str, method: str, path: str, payload=None):
    url = getattr(settings, f'{service}_url') + path
    with httpx.Client(timeout=8, headers={
        'X-Service-Token': settings.internal_token,
        'X-Request-ID': request_id.get() or operation_id.get(),
        'X-Operation-ID': operation_id.get(),
    }) as client:
        response = client.request(method, url, json=payload)
        response.raise_for_status()
        return response.json()
```
- **Phân biệt lỗi nghiệp vụ (`4xx`) vs lỗi kết nối (retry backoff)** (`services/rental-service/app/sagas.py`):
```python
except httpx.HTTPStatusError as error:
    code = error.response.status_code
    if code in (400, 404, 409, 422) and get(operation_id).kind != 'REVENUE_SYNC':
        fail(operation_id, f'Remote rejected action ({code})')
    else:
        retry(operation_id, f'Dịch vụ tạm thời chưa sẵn sàng ({code}); hệ thống sẽ thử lại')
except Exception:
    retry(operation_id, 'Network or processing error; reconcile with same operation_id')
```

### 2. Chứng minh Hợp đồng API
- **Hợp đồng schema Pydantic nghiêm ngặt** (`services/revenue-service/app/main.py`):
```python
class Event(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source_id: str = Field(min_length=8, max_length=100, pattern=r'^[A-Za-z0-9-]+$')
    order_id: str = Field(min_length=1, max_length=36)
    stage: Literal['HANDOVER', 'RETURN']
    occurred_at: datetime
    total: int = Field(strict=True, ge=0, le=10**15)
    lines: list[Line] = Field(max_length=90)
```
- **Hợp đồng Idempotency & chống ghi trùng (`409` nếu lệch dữ liệu)** (`services/revenue-service/app/main.py`):
```python
@app.post('/internal/events', dependencies=[Depends(internal)])
def record(data: Event, session=Depends(db)):
    ...
    if old:
        if old.id != data.source_id or old.fingerprint != digest:
            raise HTTPException(409, 'Source business event already recorded with different data')
        return {'accepted': True, 'source_id': old.id}
```
- **Hợp đồng chống tranh chấp thiết bị cuối** (`services/equipment-service/app/main.py` + `schema_0001.sql`):
```sql
CONSTRAINT no_unit_overlap EXCLUDE USING gist (
    unit_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&
) WHERE (active)
```

---

## Phần 6. Một số câu hỏi phụ giảng viên hay hỏi khi bảo vệ

1. **Tại sao có thư mục `services/common/` dùng chung?**
   `common/` chỉ chứa thư viện hạ tầng & quy tắc thuần (xác thực JWT bằng `public.pem`, HTTP client, logging, pagination, công thức tính ngày/quá hạn), không chứa model DB của service nào và được copy độc lập vào từng Docker image khi build.
2. **Tại sao phí phạt quá hạn (`OVERDUE`) không cộng về ngày bàn giao?**
   Doanh thu hạch toán theo thời điểm phát sinh thực tế (`occurred_at` theo múi giờ `Asia/Ho_Chi_Minh`): tiền thuê (`RENTAL`) + phí giao hàng (`SHIPPING`) ghi nhận vào **ngày bàn giao**; phí quá hạn (`OVERDUE`) và bồi thường (`COMPENSATION`) chỉ phát sinh khi trả máy nên ghi nhận vào **ngày trả**.
3. **Tại sao trong `docker-compose.yml` có tên volume `payment-db`?**
   Database thực tế đã đổi chuẩn sang `revenue_db`; tên volume vật lý cũ chỉ được giữ lại khi chuyển đổi sang mô hình thanh toán trực tiếp nhằm bảo toàn dữ liệu lịch sử trong schema `legacy_payment` chỉ đọc (zero data loss).
4. **Tại sao chạy PostgreSQL trong Docker thay vì cài trực tiếp trên Windows (kèm pgAdmin 4)?**
   PostgreSQL trong Docker chính là DB thật (pgAdmin 4 chỉ là công cụ giao diện). Dùng Docker giúp chạy **3 máy chủ DB tách biệt hoàn toàn** đúng chuẩn Database-per-Service, đồng nhất phiên bản PostgreSQL 16 + extension `btree_gist` trên mọi máy và cô lập hoàn toàn môi trường test mà không đụng DB chính.
5. **Tại sao không làm nút Backup trực tiếp trên giao diện Admin?**
   Để giữ nguyên tắc cô lập và bảo mật SOA: container web không được cấp quyền Docker socket (`/var/run/docker.sock`) hay quyền truy cập chéo cả 3 DB; thay vào đó dùng script `backup.bat` chạy từ máy host để sao lưu đồng bộ cả 3 DB + kho ảnh và mã hóa AES-GCM.
