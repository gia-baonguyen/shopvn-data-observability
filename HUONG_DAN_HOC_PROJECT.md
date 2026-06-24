# HƯỚNG DẪN HỌC PROJECT DATA OBSERVABILITY & QUALITY
## Tài liệu toàn diện cho Fresher — Từ A đến Z

> **Đối tượng**: Bạn là người mới bước vào Data Engineering, gặp project này thấy nhiều thuật ngữ lạ và muốn hiểu trọn vẹn từ gốc.
>
> **Cách dùng**: Đọc theo thứ tự, hoặc tra Glossary (Phần 9) khi gặp từ lạ.

---

## MỤC LỤC

- [PHẦN 0: HƯỚNG DẪN ĐỌC TÀI LIỆU](#phần-0)
- [PHẦN 1: NỀN TẢNG DATA ENGINEERING](#phần-1)
- [PHẦN 2: VẤN ĐỀ — TẠI SAO CẦN PROJECT NÀY?](#phần-2)
- [PHẦN 3: GIẢI PHÁP — DATA OBSERVABILITY LÀ GÌ?](#phần-3)
- [PHẦN 4: KIẾN TRÚC PROJECT](#phần-4)
- [PHẦN 5: STACK CHI TIẾT — MỖI TOOL LÀ AI?](#phần-5)
- [PHẦN 6: CÁC KHÁI NIỆM SÂU](#phần-6)
- [PHẦN 7: END-TO-END WALKTHROUGH](#phần-7)
- [PHẦN 8: LỘ TRÌNH HỌC 12 TUẦN](#phần-8)
- [PHẦN 9: GLOSSARY (TỪ ĐIỂN A-Z)](#phần-9)
- [PHẦN 10: FAQ](#phần-10)
- [BONUS: TÀI NGUYÊN HỌC TẬP](#bonus)

---

<a id="phần-0"></a>
# PHẦN 0: HƯỚNG DẪN ĐỌC TÀI LIỆU

**TL;DR**: Đọc tuần tự nếu bạn mới hoàn toàn. Có thể nhảy sang Phần 9 (Glossary) để tra cứu nhanh.

## Đọc theo thứ tự nào?

```
Người mới hoàn toàn (chưa biết DE là gì):
  Phần 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8

Người đã biết SQL + Python cơ bản:
  Phần 2 → 3 → 5 → 6 → 7 → 8

Người chỉ muốn hiểu nhanh project:
  Phần 3 → 4 → 7

Khi gặp từ lạ ở bất kỳ đâu:
  Tra Phần 9 (Glossary)
```

## Mất bao lâu?

- **Đọc lướt (skim)**: 1-2 giờ
- **Đọc kỹ + ghi chú**: 4-6 giờ
- **Học + thực hành theo learning path**: 12 tuần (mỗi tuần 8-10 giờ)

## Kiến thức nền cần có

Tối thiểu cần biết:
- **SQL cơ bản** (SELECT, JOIN, GROUP BY)
- **Python cơ bản** (biến, hàm, list, dict)
- **Command line cơ bản** (cd, ls, mkdir)

Nếu chưa có → xem Phần 8 (Tuần 1-2).

## Cách dùng Glossary

Khi đọc gặp thuật ngữ in đậm **lần đầu**, nó sẽ được giải thích ngay.
Khi đọc gặp lại ở phần khác → tra Phần 9 (sắp xếp A-Z).

## Quy ước trong tài liệu

| Ký hiệu | Ý nghĩa |
|---------|---------|
| 📌 | Điểm quan trọng cần nhớ |
| 💡 | Mẹo / insight |
| ⚠️ | Cảnh báo / sai lầm thường gặp |
| 🎯 | Self-check question |
| 📚 | Tài liệu tham khảo |

---

<a id="phần-1"></a>
# PHẦN 1: NỀN TẢNG DATA ENGINEERING

**TL;DR**: Data Engineer xây dựng "đường ống" để dữ liệu chảy từ nguồn vào nơi phân tích. Trong phần này bạn sẽ hiểu các thuật ngữ cơ bản nhất.

## 1.1 Data Engineer làm gì?

Hình dung 1 công ty thương mại điện tử như Shopee:

```
Khách hàng click, mua hàng
         ↓
   Dữ liệu sinh ra ở khắp nơi:
   • App ghi log click
   • Database lưu đơn hàng
   • API thanh toán trả về kết quả
   • CRM lưu thông tin khách
         ↓
       (??? hỗn loạn ???)
         ↓
   Sếp muốn biết: "Doanh thu hôm nay bao nhiêu?"
```

**Data Engineer** là người xây hệ thống biến đống dữ liệu hỗn loạn đó thành bảng báo cáo rõ ràng để sếp xem.

### So sánh với các vai trò khác

| Vai trò | Làm gì | Ví dụ công việc |
|---------|--------|-----------------|
| **Data Engineer (DE)** | Xây "đường ống" chuyển dữ liệu | Viết pipeline lấy data từ MySQL → biến đổi → đẩy vào warehouse |
| **Data Analyst (DA)** | Phân tích dữ liệu, làm dashboard | Viết SQL trả lời "tuần này bán ai mua nhiều nhất" |
| **Data Scientist (DS)** | Build model dự đoán | Train ML model dự đoán khách nào sắp churn |
| **Analytics Engineer (AE)** | Trung gian DE-DA, tập trung biến đổi | Viết dbt models để tạo bảng "sẵn dùng" cho DA |

📌 **Hiểu đơn giản**: DE = ống dẫn nước. DA = người uống nước. DS = người pha chế đồ uống đặc biệt.

## 1.2 Tại sao công ty cần Data Engineer?

Không có DE → mỗi lần sếp hỏi câu gì, analyst phải:
1. Đi xin data từ 5 phòng ban
2. Mất 2 ngày làm sạch
3. Mới trả lời được sếp

Có DE → data đã sẵn sàng trong warehouse, analyst query 5 phút có ngay.

**Giá trị thật**: DE biến dữ liệu thành "**self-service**" (tự phục vụ) cho cả công ty.

## 1.3 Vòng đời dữ liệu

Dữ liệu trong công ty đi qua 5 giai đoạn:

```
[1. SẢN SINH] → [2. THU THẬP] → [3. LƯU TRỮ] → [4. BIẾN ĐỔI] → [5. SỬ DỤNG]

  Khách click   Backend log    Database     dbt làm sạch    Dashboard
  Giao dịch     Kafka stream   Warehouse    Tính toán       ML model
  Cảm biến IoT  API call       Lake         Aggregate       Báo cáo
```

📌 **DE chịu trách nhiệm giai đoạn 2-4**. Project Data Observability **giám sát toàn bộ 5 giai đoạn**.

## 1.4 Các thuật ngữ nền tảng

### Database vs Data Warehouse vs Data Lake vs Lakehouse

Đây là 4 nơi lưu trữ dữ liệu khác nhau. Phân biệt:

#### **Database (Cơ sở dữ liệu)**

- **Là gì**: Nơi lưu data đang được app dùng để xử lý giao dịch
- **Ví dụ**: MySQL, PostgreSQL, MongoDB
- **Đặc điểm**: Nhanh khi đọc/ghi 1 dòng, không tối ưu cho query phức tạp
- **Analogy**: Như **tủ lạnh** ở nhà — lấy đồ ăn ra dùng hàng ngày

#### **Data Warehouse (Kho dữ liệu)**

- **Là gì**: Nơi lưu data phục vụ phân tích & báo cáo
- **Ví dụ**: Snowflake, BigQuery, Redshift, PostgreSQL (cho project demo)
- **Đặc điểm**: Tối ưu query trên hàng triệu/tỷ dòng, schema rõ ràng
- **Analogy**: Như **kho siêu thị** — đồ được sắp xếp theo loại, dễ tìm

#### **Data Lake (Hồ dữ liệu)**

- **Là gì**: Nơi lưu mọi loại data thô (raw), kể cả không cấu trúc
- **Ví dụ**: S3, Azure Data Lake, MinIO
- **Đặc điểm**: Lưu file (CSV, JSON, Parquet, ảnh, video), rẻ, linh hoạt
- **Analogy**: Như **kho hàng bốc xếp** — chứa hỗn độn nhưng dung lượng lớn

#### **Lakehouse**

- **Là gì**: Kết hợp Lake (rẻ, linh hoạt) + Warehouse (cấu trúc, nhanh)
- **Ví dụ**: Databricks (Delta Lake), Apache Iceberg
- **Analogy**: **Siêu thị** + **kho hàng** = bán lẻ trên kho lớn

### So sánh nhanh

| | Database | Warehouse | Lake | Lakehouse |
|---|---|---|---|---|
| Mục đích | Vận hành app | Phân tích | Lưu thô | Cả hai |
| Schema | Cứng | Cứng | Mềm/Không | Linh hoạt |
| Chi phí | Trung bình | Cao | Rẻ | Trung bình |
| Tốc độ query | Nhanh (1 dòng) | Nhanh (nhiều dòng) | Chậm | Vừa |
| Loại data | Có cấu trúc | Có cấu trúc | Mọi loại | Mọi loại |

### OLTP vs OLAP

Hai thuật ngữ này **rất phổ biến** trong DE:

#### **OLTP — Online Transaction Processing**

- **Nghĩa**: Xử lý giao dịch trực tuyến
- **Ví dụ**: Khi bạn bấm "Mua" trên Shopee → 1 giao dịch ghi vào MySQL
- **Đặc điểm**: Nhiều thao tác nhỏ, nhanh, chính xác
- **Tool điển hình**: MySQL, PostgreSQL (dùng như database)

#### **OLAP — Online Analytical Processing**

- **Nghĩa**: Xử lý phân tích trực tuyến
- **Ví dụ**: Sếp query "doanh thu 3 tháng qua theo category" → quét 100 triệu dòng
- **Đặc điểm**: Ít thao tác lớn, phức tạp, hướng đọc
- **Tool điển hình**: Snowflake, BigQuery, Clickhouse

📌 **Quy tắc thực tế**: 
- OLTP = phục vụ **app & user**
- OLAP = phục vụ **báo cáo & phân tích**

### Batch Processing vs Streaming

Hai cách xử lý dữ liệu khác nhau:

#### **Batch (Xử lý theo lô)**

- **Cách hoạt động**: Gom data lại, mỗi giờ/ngày xử lý 1 lần
- **Ví dụ**: 2h sáng mỗi đêm, chạy job tính doanh thu hôm qua
- **Ưu**: Đơn giản, rẻ, dễ debug
- **Nhược**: Có độ trễ (latency)
- **Tool**: Airflow + dbt + Spark batch

#### **Streaming (Xử lý dòng)**

- **Cách hoạt động**: Data tới đâu xử lý đến đó (gần real-time)
- **Ví dụ**: Fraud detection — phát hiện giao dịch lừa đảo trong < 1 giây
- **Ưu**: Real-time, phản ứng nhanh
- **Nhược**: Phức tạp, đắt, khó debug
- **Tool**: Kafka + Flink + Spark Streaming

📌 **Project của bạn dùng batch** (đơn giản hơn cho người mới). Streaming sẽ học sau.

### ETL vs ELT

Hai workflow xử lý dữ liệu khác nhau:

#### **ETL — Extract, Transform, Load**

```
[Source] → Extract → Transform (làm sạch, biến đổi) → Load → [Warehouse]
                         ↑
                    Xử lý ở đây
                  (server riêng)
```

- **Extract**: Lấy data từ nguồn
- **Transform**: Biến đổi (clean, join, aggregate) **TRƯỚC** khi load
- **Load**: Đẩy vào warehouse

#### **ELT — Extract, Load, Transform**

```
[Source] → Extract → Load → [Warehouse] → Transform
                                                ↑
                                          Xử lý ở đây
                                        (chính warehouse)
```

- **Extract**: Lấy data từ nguồn
- **Load**: Đẩy thẳng vào warehouse (raw)
- **Transform**: Biến đổi **SAU** trong warehouse

📌 **Tại sao ELT thắng thế hiện nay**:
- Warehouse hiện đại (Snowflake, BigQuery) cực mạnh
- Tận dụng compute của warehouse hợp lý hơn
- Dễ tái xử lý nếu logic thay đổi (data thô vẫn còn)

→ **Project của bạn dùng ELT pattern** với dbt làm Transform.

### Pipeline là gì?

**Pipeline** = đường ống dẫn dữ liệu, gồm chuỗi các bước được tự động hóa.

Ví dụ pipeline:
```
1. Mỗi 2h sáng:
2. Lấy dữ liệu từ MySQL.orders
3. Lấy dữ liệu từ MongoDB.events
4. Join 2 nguồn lại
5. Tính revenue per user
6. Load vào warehouse.fct_revenue
7. Refresh dashboard
```

→ Toàn bộ chuỗi này được **orchestrate** (điều phối) bởi tool như Airflow.

### Schema là gì?

**Schema** = cấu trúc của bảng/dữ liệu (cột nào, kiểu gì).

Ví dụ schema bảng `users`:
```
user_id     INTEGER       NOT NULL
email       VARCHAR(255)  NOT NULL
created_at  TIMESTAMP     NOT NULL
age         INTEGER       NULLABLE
```

Schema giống "bản thiết kế" của ngôi nhà — nói cho bạn biết tòa nhà có những phòng nào, mỗi phòng kích thước bao nhiêu.

## 1.5 Self-check Phần 1

🎯 Tự trả lời (không xem lại):

1. Data Engineer khác Data Analyst ở điểm nào?
2. Phân biệt OLTP và OLAP — mỗi cái dùng cho gì?
3. Khi nào dùng Data Warehouse, khi nào dùng Data Lake?
4. ETL khác ELT chỗ nào? Tại sao ELT đang thắng?
5. Pipeline là gì? Cho ví dụ về 1 pipeline đơn giản.

**Bạn nên hiểu rằng**: 
- DE xây "hạ tầng" cho data
- Warehouse là nơi data sạch sẵn để phân tích
- ELT + Batch là pattern phổ biến cho project của bạn

---

<a id="phần-2"></a>
# PHẦN 2: VẤN ĐỀ — TẠI SAO CẦN PROJECT NÀY?

**TL;DR**: Có 1 loại lỗi cực kỳ nguy hiểm trong DE: **lỗi mà không ai biết là có lỗi**. Project sinh ra để bắt loại lỗi này.

## 2.1 Silent Data Failure — Lỗi câm

Hãy tưởng tượng tình huống này:

> 8h sáng thứ Hai, CEO mở dashboard:
> "Doanh thu hôm qua: **200 triệu** ✅"
> 
> CEO ra quyết định cắt budget marketing.
> 
> 3 ngày sau phát hiện: con số thật là **2 tỷ**, dashboard tính sai.
> 
> Hậu quả: cắt nhầm budget → mất khách hàng → mất thật **5 tỷ doanh thu**.

**Silent data failure** = lỗi mà:
- Code chạy không báo lỗi ✅
- Pipeline xanh ✅
- Server bình thường ✅
- **Nhưng data SAI** ❌

Đây là loại lỗi **đáng sợ nhất** vì:
- Không ai biết → tiếp tục dùng data sai
- Khi phát hiện thì đã muộn
- Mất niềm tin của business với data team

📌 **Insight quan trọng**: Pipeline pass test code KHÔNG có nghĩa data đúng. Đây là khoảng trống mà project lấp vào.

## 2.2 Năm loại lỗi dữ liệu phổ biến

### Loại 1: Schema Drift (Cấu trúc trôi dạt)

**Drift** = trôi dạt. **Schema drift** = cấu trúc dữ liệu thay đổi mà không báo trước.

**Tình huống thật**:
- Backend team đổi cột `user_email` → `email_address`
- Không báo data team
- Pipeline vẫn chạy nhưng cột `user_email` bị NULL toàn bộ
- Email marketing không gửi được → mất khách

**Tại sao xảy ra**: Backend coi cột là "của họ", không biết downstream (data team) đang dùng.

### Loại 2: Freshness Issue (Dữ liệu cũ)

**Freshness** = độ tươi của data.

**Tình huống thật**:
- Job sync từ Salesforce bị treo lúc 3h sáng
- Không lỗi, chỉ "không chạy"
- Sáng 8h CEO xem dashboard dùng data của **2 ngày trước**
- Ra quyết định dựa trên thông tin lỗi thời

📌 **Quy tắc**: Data cũ thường **nguy hiểm hơn** không có data. Vì không có data → user biết. Data cũ → user tưởng là mới.

### Loại 3: Quality Issue (Chất lượng kém)

Bao gồm nhiều loại con:

| Loại | Ví dụ | Hậu quả |
|------|-------|---------|
| **NULL bất thường** | Cột `email` 30% NULL (bình thường 0%) | Marketing campaign fail |
| **Duplicate** | Đơn hàng `order_id=123` xuất hiện 2 lần | Doanh thu phồng giả |
| **Sai format** | Email = "abc" (không có @) | App lỗi khi gửi mail |
| **Out of range** | `age = 200` | Phân tích nhân khẩu học sai |
| **Inconsistent** | `country = "VN"` chỗ này, `"Vietnam"` chỗ khác | Group by sai |

### Loại 4: Cross-system Inconsistency (Hệ thống lệch nhau)

**Tình huống thật**: Cùng 1 đơn hàng, 3 hệ thống nói 3 trạng thái khác nhau:
- MySQL: status = `cancelled`
- Elasticsearch: status = `pending`
- Warehouse: status = `paid`

Khách hàng thấy app báo "đang chờ ship" cho đơn đã hủy → khiếu nại.

### Loại 5: Semantic Drift (Nghĩa thay đổi)

**Semantic** = ngữ nghĩa. **Semantic drift** = nghĩa của data thay đổi.

**Tình huống thật**: 
- Cột `status` trước có 5 giá trị
- Backend release v3 thêm 2 giá trị mới: `partial_refund`, `disputed`
- Code dashboard cũ filter `status IN ('paid', 'shipped', 'delivered')` → bỏ sót → doanh thu thiếu 8%

⚠️ **Schema KHÔNG đổi** (vẫn VARCHAR). **Nghĩa** đổi. Đây là loại lỗi cực khó bắt nếu không có observability.

## 2.3 Một ngày ác mộng (khi KHÔNG có observability)

```
08:15 — CEO: "Doanh thu hôm qua sao chỉ 200tr? Tuần trước 2 tỷ!"
08:16 — Bạn (DE) hoảng loạn
08:20 — Mở Airflow: TẤT CẢ XANH ✅
08:25 — Mở error log: KHÔNG CÓ ERROR
08:30 — Bắt đầu query thủ công từng bảng...
09:00 — Query bảng staging — bình thường
09:30 — Query bảng dimension — bình thường  
10:00 — Query bảng fact — phát hiện cột `revenue_vnd` toàn 0
10:30 — Trace ngược: phát hiện API tỷ giá trả về NULL
11:00 — Fix
11:30 — Re-run pipeline
12:00 — Dashboard có số đúng
12:01 — CEO: "Tại sao sáng nay show sai? Tôi đã họp với board rồi!"

Bạn mất 4 tiếng. CEO mất niềm tin. Bạn cập nhật CV.
```

## 2.4 Tại sao monitoring thông thường KHÔNG đủ?

Bạn có thể nghĩ: "Đã có Datadog/Prometheus rồi, cần gì observability data?"

So sánh:

| Loại lỗi | Server Monitoring | Data Observability |
|----------|-------------------|---------------------|
| Server crash | ✅ Phát hiện | ❌ Không liên quan |
| CPU cao | ✅ Phát hiện | ❌ Không liên quan |
| Code throw exception | ✅ Phát hiện | ⚠️ Có thể |
| **NULL spike** | ❌ Không thấy | ✅ Phát hiện |
| **Schema drift** | ❌ Không thấy | ✅ Phát hiện |
| **Freshness breach** | ❌ Không thấy | ✅ Phát hiện |
| **Duplicate** | ❌ Không thấy | ✅ Phát hiện |
| **Semantic drift** | ❌ Không thấy | ✅ Phát hiện |

📌 **Insight quan trọng**: 
- Server monitoring = "máy có chạy không?"
- Data observability = "kết quả có đúng không?"

→ 2 mảng **bổ sung** nhau, không thay thế.

## Self-check Phần 2

🎯 Tự trả lời:

1. Silent data failure khác lỗi thông thường ra sao?
2. Cho 3 ví dụ schema drift gây hậu quả nghiêm trọng.
3. Tại sao freshness issue nguy hiểm hơn data missing?
4. Semantic drift là gì? Có dùng schema validator bắt được không?
5. Server monitoring và data observability khác nhau chỗ nào?

**Bạn nên hiểu rằng**: 
- Lỗi data ≠ lỗi code
- Phải có 1 lớp giám sát riêng cho data
- Đó chính là sứ mệnh của project này

---

<a id="phần-3"></a>
# PHẦN 3: GIẢI PHÁP — DATA OBSERVABILITY LÀ GÌ?

**TL;DR**: Observability = "khả năng quan sát". Data observability = giám sát chất lượng + lineage + freshness của data 24/7.

## 3.1 Observability — Nguồn gốc của thuật ngữ

**Observability** (khả năng quan sát) có gốc từ **control theory** (lý thuyết điều khiển) — ngành toán/kỹ thuật.

Định nghĩa gốc: "Khả năng suy luận trạng thái bên trong của hệ thống từ output bên ngoài".

Ví dụ đời thường:
- Bạn nhìn đồng hồ tốc độ xe → biết xe chạy bao nhiêu km/h (observable)
- Bạn KHÔNG biết động cơ đang nóng bao nhiêu nếu không có cảm biến nhiệt (not observable)

**Áp dụng cho phần mềm**: Observability = có đủ tín hiệu để hiểu hệ thống đang làm gì, khi nào nó sai.

## 3.2 Ba trụ cột Observability cổ điển

Trong DevOps, observability có 3 thành phần:

### Logs (Nhật ký)
- Ghi lại sự kiện đã xảy ra
- Ví dụ: "User 123 logged in at 10:23:15"
- Tool: ELK Stack, Loki

### Metrics (Số đo)
- Số đo theo thời gian
- Ví dụ: CPU = 78%, request/sec = 1234
- Tool: Prometheus, InfluxDB

### Traces (Vết)
- Theo dõi 1 request đi qua nhiều service
- Ví dụ: API call → service A → service B → DB → response
- Tool: Jaeger, Zipkin

📌 **Phiên bản cho data**: Logs (pipeline events), Metrics (data stats), Traces (lineage).

## 3.3 Năm trụ cột của Data Observability

Đây là framework **chính thức** mà industry dùng (do Monte Carlo phổ biến hóa):

### Trụ cột 1: Freshness (Độ tươi)

**Câu hỏi**: Data có được update đúng lịch không?

**Đo gì**:
- Lần cuối bảng được update?
- Có vượt SLA freshness không?

**Ví dụ alert**:
> Bảng `fct_orders` chưa update 6h (SLA: 1h) → CRITICAL

### Trụ cột 2: Distribution (Phân phối)

**Câu hỏi**: Giá trị trong cột có "bình thường" không?

**Đo gì**:
- NULL rate có spike không?
- Min/max có vô lý không?
- Phân phối có shift không?

**Ví dụ alert**:
> Cột `revenue` có 30% NULL hôm nay (baseline 0.1%) → CRITICAL

### Trụ cột 3: Volume (Khối lượng)

**Câu hỏi**: Số dòng có đúng kỳ vọng không?

**Đo gì**:
- Row count hôm nay vs lịch sử
- Tăng/giảm bất thường

**Ví dụ alert**:
> Bảng `events` hôm nay có 5,000 dòng (baseline 50,000 ± 5,000) → WARNING

### Trụ cột 4: Schema (Cấu trúc)

**Câu hỏi**: Cấu trúc bảng có thay đổi không?

**Đo gì**:
- Cột mới được thêm
- Cột cũ bị xóa
- Kiểu dữ liệu thay đổi

**Ví dụ alert**:
> `users` table: cột `email` đổi từ VARCHAR(255) → VARCHAR(100) → INFO

### Trụ cột 5: Lineage (Dòng chảy)

**Câu hỏi**: Data đến từ đâu, đi đâu?

**Đo gì**:
- Upstream: bảng này được tạo từ những nguồn nào?
- Downstream: bảng này được dùng ở dashboard/model nào?

**Ví dụ use case**:
> Bảng A bị lỗi → check lineage → biết 11 dashboard, 2 ML model sẽ ảnh hưởng → notify owners

## 3.4 Project của bạn = 5 trụ cột

Mỗi trụ cột sẽ map vào tool:

| Trụ cột | Tool trong project |
|---------|---------------------|
| Freshness | Great Expectations + Elementary |
| Distribution | Great Expectations + Elementary (anomaly) |
| Volume | Elementary (anomaly detection) |
| Schema | Great Expectations + dbt |
| Lineage | OpenLineage + Marquez |
| **Tất cả → Visualization** | Grafana |
| **Tất cả → Alerting** | Alertmanager → Slack |

## Self-check Phần 3

🎯 Tự trả lời:

1. Observability gốc từ ngành nào? Nghĩa cơ bản là gì?
2. Kể tên 5 trụ cột Data Observability.
3. Mỗi trụ cột trả lời câu hỏi gì?
4. Trong project bạn, tool nào lo trụ cột Lineage?
5. Tại sao Grafana không phải là 1 trong 5 trụ cột?

**Bạn nên hiểu rằng**: 
- Observability ≠ Monitoring đơn thuần — sâu hơn nhiều
- 5 trụ cột là "framework chuẩn" để nói chuyện với senior engineer
- Mỗi tool trong project phục vụ 1 hoặc nhiều trụ cột

---

<a id="phần-4"></a>
# PHẦN 4: KIẾN TRÚC PROJECT — BIRD'S EYE VIEW

**TL;DR**: Project có 10 tools, chia thành 4 tầng. Mỗi tầng làm 1 nhiệm vụ rõ ràng.

## 4.1 Sơ đồ tổng thể

```
┌─────────────────────────────────────────────────────────────────┐
│                     SOURCE SYSTEMS                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │  MySQL   │  │ MongoDB  │  │   APIs   │  │   Files  │         │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘         │
└───────┼─────────────┼─────────────┼─────────────┼───────────────┘
        │             │             │             │
        └─────────────┴─────┬───────┴─────────────┘
                            │
                            ▼
        ┌──────────────────────────────────────────┐
        │ TẦNG 1: ORCHESTRATION (Điều phối)        │
        │ ┌────────────────────────────────────┐   │
        │ │  Apache Airflow                    │   │
        │ │  (Lên lịch + chạy pipelines)       │   │
        │ └────────────────────────────────────┘   │
        └──────────────────┬───────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────────┐
        │ TẦNG 2: STORAGE + TRANSFORM              │
        │ ┌────────────┐    ┌──────────────────┐   │
        │ │ PostgreSQL │◄──►│  dbt             │   │
        │ │ (Warehouse)│    │  (Transformation)│   │
        │ └────────────┘    └──────────────────┘   │
        └──────────────────┬───────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────────┐
        │ TẦNG 3: OBSERVABILITY (Trái tim project) │
        │ ┌──────────────┐  ┌──────────────┐       │
        │ │   Great      │  │  Elementary  │       │
        │ │ Expectations │  │  (anomaly)   │       │
        │ └──────────────┘  └──────────────┘       │
        │ ┌──────────────┐  ┌──────────────┐       │
        │ │ OpenLineage  │─►│   Marquez    │       │
        │ │ (emitter)    │  │  (lineage UI)│       │
        │ └──────────────┘  └──────────────┘       │
        └──────────────────┬───────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────────┐
        │ TẦNG 4: MONITORING + ALERTING            │
        │ ┌────────────┐  ┌─────────┐  ┌────────┐  │
        │ │ Prometheus │─►│ Grafana │  │ Alert- │  │
        │ │ (metrics)  │  │(dashbrd)│  │manager │  │
        │ └────────────┘  └─────────┘  └────┬───┘  │
        └─────────────────────────────────────│────┘
                                              │
                                              ▼
                                       ┌──────────┐
                                       │  Slack   │
                                       └──────────┘

        ┌──────────────────────────────────────────┐
        │  Toàn bộ chạy trong Docker Compose       │
        └──────────────────────────────────────────┘
```

## 4.2 Data Flow — Dữ liệu chảy ra sao?

```
1. Dữ liệu thô từ Source (MySQL, MongoDB, API)
        ↓
2. Airflow trigger lấy về (Extract + Load)
        ↓
3. Đẩy vào PostgreSQL warehouse (raw layer)
        ↓
4. dbt biến đổi: raw → staging → mart
        ↓
5. Tại mỗi bước:
   - Great Expectations check quality
   - OpenLineage emit lineage event → Marquez
   - Elementary check anomaly
   - Prometheus thu thập metric
        ↓
6. Grafana hiển thị tổng thể
        ↓
7. Nếu có lỗi: Alertmanager → Slack
```

## 4.3 Control Flow — Ai trigger ai?

```
Airflow (nhạc trưởng)
   ├── Trigger: Extract jobs (theo lịch)
   ├── Trigger: dbt run
   ├── Trigger: Great Expectations check
   └── Trigger: Elementary monitors

OpenLineage (passive)
   └── Auto-emit khi Airflow/dbt chạy

Prometheus (pull model)
   └── Scrape metrics từ tools mỗi 15s

Grafana (passive)
   └── Query Prometheus khi user mở dashboard

Alertmanager
   └── Watch Prometheus → fire alert khi vi phạm rule
```

📌 **Insight**: Có 2 kiểu giao tiếp:
- **Active**: Airflow điều phối — chủ động trigger
- **Passive/Pull**: Prometheus tự đến scrape metrics

## 4.4 Bốn tầng của hệ thống

| Tầng | Chức năng | Tools |
|------|-----------|-------|
| **1. Orchestration** | Lên lịch, điều phối | Airflow |
| **2. Storage + Transform** | Lưu data + biến đổi | PostgreSQL + dbt |
| **3. Observability** | Giám sát chất lượng + lineage | Great Expectations, OpenLineage, Marquez, Elementary |
| **4. Monitoring + Alert** | Hiển thị + cảnh báo | Prometheus, Grafana, Alertmanager |

💡 **Mẹo nhớ**: Nghĩ project như **nhà máy**:
- Tầng 1 = Quản đốc (điều phối nhân công)
- Tầng 2 = Dây chuyền sản xuất (biến nguyên liệu → sản phẩm)
- Tầng 3 = QC (kiểm tra chất lượng)
- Tầng 4 = Phòng giám sát (camera + còi báo động)

## Self-check Phần 4

🎯 Tự trả lời:

1. Project có bao nhiêu tầng? Mỗi tầng làm gì?
2. Tool nào "chủ động" điều phối các tool khác?
3. Prometheus dùng pull model — nghĩa là gì?
4. OpenLineage hoạt động active hay passive? Tại sao?
5. Nếu Airflow ngừng, các tool khác còn chạy không?

**Bạn nên hiểu rằng**:
- Mỗi tool có vai trò rõ ràng, không chồng chéo
- Có thể swap tool (ví dụ: thay PostgreSQL bằng Snowflake) mà kiến trúc không đổi
- Đây là **layered architecture** điển hình của data platform

---

<a id="phần-5"></a>
# PHẦN 5: STACK CHI TIẾT — MỖI TOOL LÀ AI, LÀM GÌ?

**TL;DR**: 10 tools, mỗi tool 1 mục đích. Phần này là "thẻ căn cước" của từng tool.

> 📌 Mỗi tool sẽ có 5 phần đồng nhất: Là gì → Giải quyết vấn đề gì → Analogy → Thuật ngữ riêng → Trong project dùng để làm gì.

## 5.1 Apache Airflow — Orchestrator (Nhạc trưởng)

### Là gì?
Tool để **lên lịch** và **điều phối** các pipeline data. Viết bằng Python, mở mã nguồn, do Airbnb tạo ra.

### Giải quyết vấn đề gì?
Không có Airflow:
- Viết cron job → không biết job có chạy không, fail thì retry sao
- 100 jobs phụ thuộc nhau → hỗn loạn
- Muốn re-run job hôm qua → phải làm thủ công

Có Airflow:
- UI rõ ràng: job nào chạy, fail ở đâu
- Tự động retry, alert
- Quản lý dependencies giữa tasks

### Analogy
**Như nhạc trưởng dàn nhạc**: Quyết định bài nào đánh trước, nhạc cụ nào vào lúc nào, ai nghỉ ai chơi.

Hoặc: **như lịch trình bay** — chuyến nào cất cánh khi nào, từ đâu đến đâu, máy bay nào phục vụ.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **DAG** | Directed Acyclic Graph — đồ thị có hướng, không vòng. 1 DAG = 1 pipeline. Ví dụ: DAG "etl_daily" gồm 5 tasks. |
| **Task** | 1 đơn vị công việc nhỏ trong DAG. Ví dụ: task "extract_orders". |
| **Operator** | Loại task. Ví dụ: `PythonOperator` (chạy Python), `BashOperator` (chạy bash), `PostgresOperator` (chạy SQL). |
| **Scheduler** | Process quyết định khi nào DAG chạy. |
| **Executor** | Process thực sự chạy task. Có nhiều loại: LocalExecutor (1 máy), CeleryExecutor (nhiều máy). |
| **Cron expression** | Cú pháp chỉ định lịch. Ví dụ: `0 2 * * *` = mỗi ngày 2h sáng. |
| **XCom** | Cơ chế truyền data nhỏ giữa các tasks. |
| **Connection** | Lưu credentials để connect đến database/API. |

### Trong project bạn dùng để làm gì?

```python
# Ví dụ 1 DAG trong project
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

with DAG(
    'etl_daily_orders',
    schedule='0 2 * * *',  # 2h sáng mỗi ngày
    start_date=datetime(2026, 1, 1)
) as dag:
    
    extract = PythonOperator(task_id='extract', python_callable=extract_orders)
    load = PythonOperator(task_id='load', python_callable=load_to_warehouse)
    dbt_run = BashOperator(task_id='dbt_run', bash_command='dbt run')
    quality_check = PythonOperator(task_id='quality', python_callable=run_great_expectations)
    
    extract >> load >> dbt_run >> quality_check  # Định nghĩa thứ tự
```

📚 **Học Airflow ở đâu**: Marc Lamberti YouTube channel (free, chất lượng cao).

---

## 5.2 dbt (data build tool) — Transformation

### Là gì?
Tool để viết **transformation logic** (biến đổi data) bằng SQL có cấu trúc và version control. dbt = "Git cho SQL".

### Giải quyết vấn đề gì?
Không có dbt — SQL trong warehouse là mớ hỗn độn:
- Lưu trong file `.sql` rời rạc
- Không biết model A phụ thuộc model B
- Không có test, không có docs
- Code reuse khó

Có dbt:
- Tổ chức SQL thành modular **models**
- Tự động hiểu dependencies giữa models (lineage)
- Có test framework built-in
- Auto-generate documentation

### Analogy
**Như npm/pip cho SQL**: quản lý dependencies, version, reuse code.

Hoặc: **như React components cho data** — chia logic phức tạp thành các "components" nhỏ.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Model** | 1 file `.sql` định nghĩa 1 bảng/view. Ví dụ: `stg_orders.sql`. |
| **Source** | Bảng raw (chưa qua dbt). Khai báo trong `sources.yml`. |
| **Seed** | File CSV dbt load thẳng vào warehouse (ví dụ: bảng country code). |
| **Snapshot** | Cách dbt track lịch sử thay đổi (SCD Type 2). |
| **Test** | Kiểm tra data quality. Built-in: `unique`, `not_null`, `accepted_values`, `relationships`. |
| **Materialization** | Cách dbt build model: `view`, `table`, `incremental`, `ephemeral`. |
| **ref()** | Hàm để refer model khác. Ví dụ: `{{ ref('stg_orders') }}`. |
| **Jinja** | Template language dbt dùng để viết SQL dynamic. |

### Trong project bạn dùng để làm gì?

Cấu trúc thư mục dbt điển hình:
```
dbt_project/
├── models/
│   ├── staging/
│   │   ├── stg_orders.sql       # raw → clean
│   │   └── stg_users.sql
│   ├── intermediate/
│   │   └── int_user_orders.sql  # join logic phức tạp
│   └── marts/
│       └── mart_revenue.sql     # bảng cuối cho dashboard
├── tests/
│   └── revenue_positive.sql     # custom test
├── seeds/
│   └── country_codes.csv
└── dbt_project.yml
```

Ví dụ 1 model:
```sql
-- models/marts/mart_revenue.sql
SELECT 
    DATE(created_at) AS day,
    SUM(amount) AS total_revenue
FROM {{ ref('stg_orders') }}
WHERE status IN ('paid', 'shipped', 'delivered')
GROUP BY 1
```

Ví dụ test trong `schema.yml`:
```yaml
models:
  - name: mart_revenue
    columns:
      - name: day
        tests:
          - unique
          - not_null
      - name: total_revenue
        tests:
          - not_null
```

📚 **Học dbt ở đâu**: dbt Learn (free, official, có certificate).

---

## 5.3 PostgreSQL — Data Warehouse trong project

### Là gì?
**Database** mã nguồn mở, mạnh, ổn định. Trong project này dùng làm warehouse demo.

### Giải quyết vấn đề gì?
Cần nơi lưu data đã transform để query phân tích. Production thực sự thường dùng Snowflake/BigQuery (cloud, mạnh hơn cho OLAP), nhưng:
- PostgreSQL **free**, chạy local
- Đủ tốt cho demo và learning
- Syntax SQL chuẩn → kiến thức transferable

### Analogy
**Như Excel siêu mạnh** — lưu được hàng tỷ dòng, query phức tạp, có index, có transaction.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Schema** (PG) | Namespace trong DB. Ví dụ: schema `raw`, `analytics`. (Khác với "schema" nghĩa cấu trúc bảng) |
| **Index** | Cấu trúc tăng tốc query |
| **VACUUM** | Lệnh dọn rác trong PostgreSQL |
| **EXPLAIN ANALYZE** | Lệnh xem query plan |
| **Connection pooling** | Quản lý connections (PgBouncer) |

### So sánh nhanh

| | PostgreSQL | MySQL | Snowflake |
|---|------------|-------|-----------|
| Loại | RDBMS | RDBMS | Cloud DW |
| Tốt cho OLTP | ✅ | ✅ | ❌ |
| Tốt cho OLAP | ⚠️ (đủ dùng) | ❌ | ✅✅ |
| Free | ✅ | ✅ | ❌ |
| Cloud-only | ❌ | ❌ | ✅ |

### Trong project bạn dùng để làm gì?
- Lưu data raw từ source
- Lưu data đã transform (output của dbt)
- Lưu metadata của Airflow, Marquez (mỗi tool có DB riêng)

📌 **Khi nào nên dùng warehouse thật?** Khi data > 100GB hoặc cần query nhanh trên hàng tỷ dòng.

---

## 5.4 Great Expectations — Data Quality

### Là gì?
Framework Python để **define + run data quality tests**. Coi như "pytest cho data".

### Giải quyết vấn đề gì?
Bạn cần kiểm tra:
- Cột này có NULL bao nhiêu %?
- Giá trị có nằm trong range không?
- Email có đúng format không?
- Bảng có duplicate không?

Viết tay query SQL từng cái → mệt, không tái sử dụng. Great Expectations đóng gói thành **expectations** dùng lại được.

### Analogy
**Như unit test cho data**: 
- Code có pytest → assert function returns đúng
- Data có Great Expectations → assert dataframe có shape/values đúng

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Expectation** | 1 assertion về data. Ví dụ: `expect_column_values_to_not_be_null('email')` |
| **Suite** | Nhóm các expectations cho 1 bảng |
| **Checkpoint** | Cấu hình chạy: chọn suite nào + data nào |
| **DataContext** | Object chính, manage config & connections |
| **Data Docs** | HTML report tự sinh từ kết quả tests |
| **Validation** | Kết quả chạy 1 expectation/suite |

### 50+ expectations có sẵn (sample)

```python
# Column expectations
expect_column_to_exist('email')
expect_column_values_to_not_be_null('user_id')
expect_column_values_to_be_unique('order_id')
expect_column_values_to_be_between('age', 0, 120)
expect_column_values_to_match_regex('email', EMAIL_REGEX)
expect_column_values_to_be_in_set('status', ['paid', 'pending', 'cancelled'])
expect_column_value_lengths_to_be_between('phone', 9, 12)
expect_column_mean_to_be_between('rating', 3.0, 5.0)

# Table expectations  
expect_table_row_count_to_be_between(1000, 100000)
expect_table_columns_to_match_ordered_list(['id', 'name', 'email'])
expect_compound_columns_to_be_unique(['user_id', 'date'])

# Distribution
expect_column_kl_divergence_to_be_less_than('amount', distribution, threshold=0.1)
```

### Great Expectations vs dbt tests — Khác gì?

| | dbt tests | Great Expectations |
|---|-----------|---------------------|
| Tích hợp với dbt | Native | Plugin |
| Số lượng tests có sẵn | ~10 | 50+ |
| Test phức tạp | Cần viết SQL macro | Có sẵn nhiều |
| Documentation | Yes | Yes (Data Docs đẹp hơn) |
| Khi nào dùng | Tests đơn giản, gắn với model | Tests phức tạp, validation suite |

📌 **Practice**: Dùng cả 2! dbt tests cho cơ bản, GE cho phức tạp.

---

## 5.5 OpenLineage + Marquez — Lineage Tracking

### Là gì?
- **OpenLineage**: **standard** (chuẩn mở) để mô tả lineage của data. Như OpenTelemetry nhưng cho data.
- **Marquez**: **implementation** (server + UI) chứa và hiển thị lineage events theo standard OpenLineage.

### Giải quyết vấn đề gì?
Câu hỏi điển hình trong công ty:
- "Bảng `mart_revenue` được tạo từ đâu?"
- "Nếu tôi sửa `dim_products`, ai bị ảnh hưởng?"
- "Tại sao số liệu hôm nay sai? Trace ngược lineage."

Không có lineage → mò mẫm hàng giờ.
Có lineage → click 2 cái là biết.

### Analogy

**Như cây gia phả của data**:
- Bảng A là "cha" của bảng B nếu B được tạo từ A
- Trace ngược: B → A → A là con của ai?
- Trace xuôi: A có "con cháu" nào?

Hoặc: **như Google Maps cho data flow** — biết data đi từ đâu đến đâu.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Job** | 1 quá trình tạo ra/biến đổi data. Ví dụ: dbt run model X. |
| **Run** | 1 lần chạy của Job. Mỗi lần chạy có start/end time, status. |
| **Dataset** | 1 bảng/file/topic data. |
| **Facet** | Metadata phụ về Job/Run/Dataset (ví dụ: schema, owner, SQL query). |
| **Namespace** | Phân nhóm (ví dụ: `postgres://prod`, `kafka://staging`). |
| **Producer** | Tool emit lineage event (Airflow, dbt). |
| **Consumer** | Tool nhận event (Marquez). |

### Cách hoạt động

```
Airflow chạy task X
        │
        ▼
OpenLineage hook trong Airflow tự emit event:
{
  "job": "extract_orders",
  "run": {"id": "abc123", "state": "RUNNING"},
  "inputs": [{"namespace": "mysql://prod", "name": "orders"}],
  "outputs": [{"namespace": "postgres://dw", "name": "raw_orders"}]
}
        │
        ▼ HTTP POST
        │
Marquez server lưu vào PostgreSQL
        │
        ▼
Marquez UI hiển thị graph
```

### Trong project bạn dùng để làm gì?
- Tích hợp với Airflow → mỗi task auto emit lineage
- Tích hợp với dbt → mỗi model auto emit lineage
- Vào Marquez UI thấy được graph: source → staging → marts → dashboard

📚 **Tài nguyên**: openlineage.io (docs official, đọc kỹ phần "Getting Started")

---

## 5.6 Elementary — dbt Observability

### Là gì?
dbt package + UI cho **monitoring dbt projects**. Bổ sung những thứ dbt thiếu: anomaly detection, freshness alert, lineage UI mini.

### Giải quyết vấn đề gì?
dbt có tests nhưng:
- Tests chỉ pass/fail, không có "anomaly" (giá trị bất thường nhưng vẫn pass)
- Không track lịch sử (test pass hôm nay, fail mai → không biết)
- Không có UI tổng quan

Elementary thêm:
- Anomaly detection (z-score, statistical)
- Test history tracking
- Beautiful Streamlit dashboard

### Analogy
**Như "Sentry cho dbt"** — Sentry chuyên track errors cho app, Elementary chuyên track issues cho dbt.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **EDR** | Elementary Data Reliability — CLI tool |
| **Anomaly test** | Test mới Elementary thêm: kiểm tra giá trị có bất thường so với lịch sử |
| **Freshness test** | Test bảng có update đúng lịch không |
| **Volume test** | Test row count có bình thường không |

### Tại sao đã có Great Expectations vẫn cần Elementary?

| | Great Expectations | Elementary |
|---|---------------------|------------|
| Focus | Rules cứng (NULL %, range) | Anomaly (so với lịch sử) |
| Tích hợp dbt | Manual | Native |
| Time-series anomaly | ❌ | ✅ |
| UI tổng quan dbt | ❌ | ✅ |

→ Dùng **cả hai**, bổ sung nhau.

---

## 5.7 Prometheus — Metrics Database

### Là gì?
**Time-series database** + monitoring system. Mỗi 15s scrape metrics từ các tools.

### Giải quyết vấn đề gì?
Cần theo dõi metrics liên tục:
- Pipeline chạy bao lâu?
- Row count theo thời gian
- Số lỗi quality theo ngày

Lưu trong PostgreSQL? Quá nặng. Prometheus được thiết kế **chuyên** cho time-series.

### Analogy
**Như cảm biến nhiệt độ liên tục** — đo mỗi giây và lưu lại. Khi cần xem "nhiệt độ tuần qua biến động sao" → tra lịch sử.

### Thuật ngữ riêng cần biết

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Metric** | 1 số đo có tên. Ví dụ: `data_freshness_hours{table="orders"}` |
| **Label** | Tag để filter metric. Ví dụ: `{table="orders", env="prod"}` |
| **Time-series** | Dãy giá trị theo thời gian |
| **Scrape** | Prometheus gọi endpoint của tool để lấy metrics |
| **Exporter** | Process expose metrics cho Prometheus scrape |
| **PromQL** | Ngôn ngữ query Prometheus |
| **Pull model** | Prometheus chủ động đến lấy (vs Push: tool tự gửi) |

### PromQL cơ bản

```promql
# Lấy metric đơn giản
data_freshness_hours

# Filter theo label
data_freshness_hours{table="orders"}

# Aggregate
avg(pipeline_duration_seconds) by (dag)

# Rate (đạo hàm theo thời gian)
rate(quality_check_failures_total[5m])

# Threshold (dùng cho alert)
data_freshness_hours > 6
```

### Trong project bạn dùng để làm gì?
Export metrics từ:
- Airflow → pipeline duration, success rate
- dbt → model run time
- Great Expectations → quality check pass/fail
- Custom → freshness, row count

→ Prometheus lưu tất → Grafana hiển thị.

---

## 5.8 Grafana — Visualization Dashboard

### Là gì?
Tool để **vẽ dashboard** từ metrics. Hỗ trợ nhiều data sources (Prometheus, PostgreSQL, Elasticsearch...).

### Giải quyết vấn đề gì?
Có metrics trong Prometheus → cần cách xem trực quan → Grafana.

### Analogy
**Như Tableau/PowerBI nhưng cho monitoring data**, không phải business data.

### Khác gì Tableau/Power BI?

| | Grafana | Tableau / Power BI |
|---|---------|---------------------|
| Mục đích | Monitoring (DevOps, infra) | BI (business analytics) |
| Real-time | ✅ Mạnh | ⚠️ Yếu |
| Data sources | Time-series, log | SQL, Excel |
| Drag-and-drop | Vừa | Mạnh |
| Free | ✅ | ❌ (phần lớn) |

→ Trong project dùng Grafana vì project là monitoring tool.

### Thuật ngữ riêng

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Panel** | 1 biểu đồ (graph, gauge, table) |
| **Dashboard** | Tập hợp các panels |
| **Variable** | Biến để filter dashboard (ví dụ: chọn env, team) |
| **Data source** | Nguồn data (Prometheus, PostgreSQL...) |
| **Alert** | Rule trigger khi metric vượt ngưỡng (giờ thường giao cho Alertmanager) |

### Trong project bạn dùng để làm gì?
3 dashboards điển hình:
1. **Data Health Overview**: tổng quan SLA, quality score
2. **Pipeline Performance**: thời gian chạy, success rate
3. **Cost Tracking** (advanced): chi phí mỗi pipeline

---

## 5.9 Alertmanager — Alerting

### Là gì?
Component đi kèm Prometheus, **xử lý alerts**: routing, grouping, silencing, gửi notification.

### Giải quyết vấn đề gì?
Prometheus phát hiện rule violation → ai sẽ:
- Quyết định gửi alert qua kênh nào (Slack? Email?)
- Gộp nhiều alert tương tự thành 1 message
- Tắt alert tạm khi đang maintenance
→ Đó là Alertmanager.

### Analogy
**Như tổng đài 911**:
- Nhận tin báo (alerts)
- Phân loại mức độ
- Gửi đúng team xử lý (cảnh sát, cứu hỏa, cấp cứu)

### Thuật ngữ riêng

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Alert rule** | Điều kiện trigger alert (viết trong Prometheus) |
| **Severity** | Mức độ: critical, warning, info |
| **Routing** | Quy tắc gửi alert đến đâu |
| **Silencing** | Tạm tắt alert (ví dụ: deploy đang chạy) |
| **Inhibition** | 1 alert được fire → suppress alerts khác liên quan |
| **Receiver** | Đích nhận: Slack, Email, PagerDuty, webhook |

### Ví dụ config

```yaml
# alertmanager.yml
route:
  receiver: 'slack-data-team'
  routes:
    - match:
        severity: critical
      receiver: 'pagerduty-oncall'

receivers:
  - name: 'slack-data-team'
    slack_configs:
      - api_url: 'https://hooks.slack.com/...'
        channel: '#data-alerts'
```

```yaml
# prometheus rules
groups:
- name: data_quality
  rules:
  - alert: FreshnessViolation
    expr: data_freshness_hours > 6
    labels:
      severity: critical
    annotations:
      summary: "Table {{ $labels.table }} stale for {{ $value }}h"
```

---

## 5.10 Docker & Docker Compose

### Là gì?
- **Docker**: Tool đóng gói app thành **container** — chạy ở đâu cũng giống nhau.
- **Docker Compose**: Tool chạy **nhiều container** cùng lúc bằng 1 file YAML.

### Giải quyết vấn đề gì?
Project có 10 tools. Không có Docker:
- Cài Airflow, dbt, Prometheus, Grafana... mỗi cái 1 cách
- Version conflict (Python 3.8 vs 3.10)
- "Trên máy em chạy được mà" 😅

Có Docker:
- 1 lệnh `docker compose up` → tất cả chạy
- Mỗi tool 1 container độc lập
- Reproducible: máy người khác cũng chạy được

### Analogy

**Container giống hộp thuốc**: Bên trong có thuốc + giấy hướng dẫn, đóng kín. Cầm hộp đi đâu cũng dùng được, không phụ thuộc môi trường ngoài.

**Compare với VM**: VM giống căn nhà riêng (nặng nề). Container giống phòng trong chung cư (nhẹ, dùng chung tài nguyên).

### Thuật ngữ riêng

| Thuật ngữ | Nghĩa |
|-----------|-------|
| **Image** | Bản template của container. Ví dụ: `postgres:15`. |
| **Container** | Instance đang chạy của image. |
| **Dockerfile** | Recipe để build image. |
| **docker-compose.yml** | File định nghĩa nhiều containers + network |
| **Volume** | Lưu data persistent (khi container restart không mất) |
| **Network** | Containers nói chuyện với nhau qua network |
| **Port mapping** | Map port container → port máy host |

### Trong project bạn dùng để làm gì?

```yaml
# docker-compose.yml (rút gọn)
services:
  postgres:
    image: postgres:15
    volumes:
      - pg_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  airflow:
    image: apache/airflow:2.8.0
    depends_on:
      - postgres
    ports:
      - "8080:8080"

  marquez:
    image: marquezproject/marquez:latest
    depends_on:
      - postgres
    ports:
      - "5000:5000"

  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"

volumes:
  pg_data:
```

Chạy:
```bash
docker compose up -d
```

→ Tất cả 10 tools chạy.

📚 **Học Docker ở đâu**: TechWorld with Nana YouTube (free, dễ hiểu).

## Self-check Phần 5

🎯 Tự trả lời:

1. Airflow giải quyết vấn đề gì so với crontab?
2. DAG trong Airflow là gì?
3. dbt và SQL thường khác gì?
4. Đã có dbt tests rồi, tại sao cần Great Expectations?
5. OpenLineage và Marquez khác nhau ra sao?
6. Prometheus dùng pull hay push model? Sự khác biệt?
7. Grafana khác Tableau ở điểm nào?
8. Tại sao project cần Docker?
9. Volume trong Docker dùng để làm gì?
10. Liệt kê 10 tools trong project + vai trò 1 câu mỗi cái.

**Bạn nên hiểu rằng**:
- Mỗi tool sinh ra để giải quyết 1 pain point cụ thể
- Khi học, đừng nhồi cú pháp — hiểu **tại sao** trước
- Có thể swap tool tương đương (Airflow ↔ Prefect, Marquez ↔ DataHub)

---

<a id="phần-6"></a>
# PHẦN 6: CÁC KHÁI NIỆM SÂU

**TL;DR**: Đây là các khái niệm "đặc sản" của DE. Hiểu được thì bạn nói chuyện ngang hàng senior.

## 6.1 SCD — Slowly Changing Dimensions

**SCD** = Slowly Changing Dimensions = "chiều biến đổi chậm".

### Vấn đề
Khách hàng đổi địa chỉ. Bạn lưu thế nào?

**Option 1**: Ghi đè (overwrite)
```
customer_id=1, address="Hà Nội"
→ User chuyển nhà
→ customer_id=1, address="HCM"  (overwrite)
```
→ Mất lịch sử. Không trả lời được "đơn hàng cũ ship đi đâu".

**Option 2**: Lưu lịch sử
```
customer_id=1, address="Hà Nội", valid_from=2020, valid_to=2024
customer_id=1, address="HCM",    valid_from=2024, valid_to=NULL
```
→ Giữ lịch sử nhưng phức tạp.

### 3 loại SCD

| Type | Cách làm | Khi nào dùng |
|------|----------|--------------|
| **Type 1** | Ghi đè (Option 1) | Không quan tâm lịch sử |
| **Type 2** | Thêm row mới với valid_from/to (Option 2) | Cần audit/historical analysis |
| **Type 3** | Thêm cột `previous_address` (chỉ lưu 1 lịch sử) | Chỉ cần biết "trước đây là gì" |

📌 **Type 2 phổ biến nhất** trong warehouse. dbt có `snapshots` để tự động hóa.

⚠️ **Anti-pattern bạn đã thấy ở incident #3**: SCD bị overwrite nhầm → mất lịch sử → mọi report cũ sai.

## 6.2 CDC — Change Data Capture

**CDC** = Change Data Capture = "Bắt thay đổi data".

### Vấn đề
Bảng `orders` ở MySQL production có 100 triệu dòng. Bạn muốn sync sang warehouse:
- Full reload mỗi đêm? → Quá nặng, tốn nhiều giờ
- Chỉ lấy "thay đổi từ hôm qua"? → Nhưng làm sao biết dòng nào đã đổi?

### Giải pháp: CDC
Đọc **transaction log** của database (MySQL: binlog, PostgreSQL: WAL).
- DB write/update/delete → log
- CDC tool đọc log → emit events
- Warehouse nhận events → update

### Tool CDC phổ biến
- **Debezium** (open-source, Kafka-based)
- **Airbyte** (có CDC connectors)
- **Fivetran** (SaaS)

### CDC vs Batch sync

| | Batch (cron) | CDC |
|---|--------------|-----|
| Latency | Hour/day | Seconds |
| DB load | High (full scan) | Low (log reader) |
| Setup | Đơn giản | Phức tạp |
| Cho streaming | Không | Có |

📌 Project bạn dùng batch (đơn giản cho fresher). CDC là mở rộng tương lai.

## 6.3 Data Contract

### Là gì?
**Hợp đồng** giữa producer (team backend) và consumer (data team) về data:
- Schema chính xác
- Semantic (nghĩa của từng cột)
- SLA (freshness, availability)
- Quy trình thay đổi (breaking change policy)

### Tại sao cần?
Vấn đề thường thấy: backend tự ý đổi schema → data team chết khóc.

Có contract → backend phải tuân theo, đổi schema phải báo trước.

### Ví dụ contract (YAML)

```yaml
contract:
  name: orders
  version: 2.0
  owner: backend-team
  consumers: [data-team, ml-team]
  
  schema:
    order_id: 
      type: uuid
      description: "Globally unique order id"
    amount:
      type: integer
      unit: VND
      range: [1000, 1_000_000_000]
    status:
      type: enum
      values: [pending, paid, shipped, delivered, cancelled]
  
  sla:
    freshness: 5_minutes
    availability: 99.95%
  
  breaking_changes:
    notice_period: 30_days
    approval_required: [data-team-lead]
```

📌 Data contract là **trend hot 2025-2026**. Học khái niệm này = lợi thế lớn.

## 6.4 Idempotency

**Idempotent** = chạy nhiều lần vẫn ra cùng kết quả.

### Tại sao quan trọng?
Pipeline fail giữa chừng → retry. Nếu không idempotent:
- Lần 1: insert 1000 rows, fail
- Retry: insert thêm 1000 rows → duplicate!

### Cách làm pipeline idempotent

**Bad**:
```sql
INSERT INTO fct_orders SELECT * FROM staging;
```
→ Retry = duplicate.

**Good**:
```sql
-- Dùng MERGE (upsert)
MERGE INTO fct_orders dst
USING staging src ON dst.order_id = src.order_id
WHEN MATCHED THEN UPDATE SET ...
WHEN NOT MATCHED THEN INSERT ...
```
→ Retry safe.

Hoặc:
```sql
-- Delete + insert theo partition
DELETE FROM fct_orders WHERE date = '2026-06-13';
INSERT INTO fct_orders SELECT * FROM staging WHERE date = '2026-06-13';
```
→ Cùng date chạy lại OK.

📌 Idempotency = nguyên tắc **vàng** trong DE.

## 6.5 Bronze / Silver / Gold — Medallion Architecture

Pattern Databricks phổ biến hóa. Chia data thành 3 lớp:

```
[Source]
   ↓
[BRONZE] — Raw, chưa xử lý
   ↓ (clean, validate)
[SILVER] — Đã clean, deduplicated, conformed
   ↓ (aggregate, business logic)
[GOLD] — Sẵn sàng cho dashboard/ML
```

### Ví dụ cụ thể

**Bronze**: `raw_orders` — copy y nguyên từ MySQL, có cả NULL, duplicate.

**Silver**: `stg_orders` — đã filter test orders, fix encoding, dedupe.

**Gold**: `mart_revenue_daily` — aggregate, ready cho dashboard.

📌 Trong dbt convention:
- Bronze = sources
- Silver = staging/intermediate
- Gold = marts

## 6.6 SLA / SLO / SLI cho Data

Khái niệm từ SRE (Site Reliability Engineering), áp dụng cho data:

| Term | Nghĩa | Ví dụ |
|------|-------|-------|
| **SLI** (Indicator) | Số đo gì | Freshness hours, quality % |
| **SLO** (Objective) | Mục tiêu nội bộ | Freshness < 1h cho 99% bảng |
| **SLA** (Agreement) | Cam kết với customer | Dashboard data fresh < 6h, nếu vi phạm bồi thường |

📌 Quy tắc: **SLO chặt hơn SLA** (để có buffer phòng sự cố).

## 6.7 MTTD / MTTR

- **MTTD** = Mean Time To Detect (thời gian trung bình để phát hiện sự cố)
- **MTTR** = Mean Time To Recover (thời gian trung bình để khôi phục)

### Mục tiêu project bạn

| Metric | Không có observability | Có observability |
|--------|------------------------|-------------------|
| MTTD | 4-24 giờ | < 1 phút |
| MTTR | 2-8 giờ | 15-60 phút |

→ Đây là số đo "**giá trị**" project mang lại.

## 6.8 Backfill

### Là gì?
Chạy lại pipeline cho data cũ.

### Khi nào cần?
- Pipeline mới deploy → cần fill data quá khứ
- Phát hiện bug → cần re-process data từ ngày X
- Đổi business logic → re-run tất cả

### Làm sao?
Airflow có lệnh:
```bash
airflow dags backfill -s 2026-01-01 -e 2026-06-13 etl_orders
```

⚠️ **Backfill nguy hiểm** nếu pipeline không idempotent → duplicate.

## 6.9 Anomaly Detection — Giải thích đơn giản

### Z-score (Đơn giản nhất)

Công thức:
```
z = (giá_trị_hôm_nay - trung_bình_lịch_sử) / độ_lệch_chuẩn
```

- z > 3 → bất thường (3 sigma rule)
- z > 5 → cực bất thường

Ví dụ:
- Row count: baseline 50,000 ± 2,000
- Hôm nay: 100,000
- z = (100,000 - 50,000) / 2,000 = **25** → 🚨

### IQR (Interquartile Range)

- Q1 = percentile 25%
- Q3 = percentile 75%
- IQR = Q3 - Q1
- Outlier: value < Q1 - 1.5*IQR hoặc > Q3 + 1.5*IQR

→ Mạnh hơn z-score khi data không phân phối chuẩn.

### Isolation Forest (Machine Learning)

- Random forest cho anomaly
- Anomaly = data point "dễ bị isolate" trong tree
- Tốt cho multi-dimensional anomaly (nhiều cột cùng lúc)
- Library: PyOD, scikit-learn

📌 Elementary dùng z-score là chính (đơn giản, hiệu quả). Advanced project có thể add Isolation Forest.

## 6.10 Column-level vs Table-level Lineage

### Table-level
"Bảng A → Bảng B" — biết được dependencies giữa bảng.

### Column-level
"Cột `A.x` → Cột `B.y`" — biết được dòng chảy đến từng cột.

### Khi nào cần column-level?
- Privacy: cột `email` ở source đi đến đâu? (GDPR)
- Debug chính xác: "doanh thu sai" → cột `revenue` được tính từ đâu?

### Trade-off
- Column-level **chi tiết hơn** nhưng **khó implement**
- Marquez mới support table-level tốt, column-level beta
- DataHub có column-level tốt hơn

## Self-check Phần 6

🎯 Tự trả lời:

1. SCD Type 2 khác Type 1 ra sao? Khi nào dùng cái nào?
2. CDC giải quyết vấn đề gì so với batch sync?
3. Data Contract có gì khác schema definition?
4. Pipeline idempotent là gì? Cho ví dụ làm sao đạt được.
5. Bronze/Silver/Gold tương ứng với staging/intermediate/marts ở dbt như nào?
6. Phân biệt SLI, SLO, SLA.
7. MTTD và MTTR khác nhau ra sao?
8. Z-score = 4 nghĩa là gì?
9. Khi nào cần column-level lineage?
10. Backfill là gì? Nguy hiểm gì nếu pipeline không idempotent?

**Bạn nên hiểu rằng**:
- Đây là "language" của senior DE — hiểu để giao tiếp
- Mỗi khái niệm xuất phát từ vấn đề thực tế
- Không cần thuộc lòng, biết khi nào dùng là đủ

---

<a id="phần-7"></a>
# PHẦN 7: END-TO-END WALKTHROUGH — MỘT NGÀY TRONG ĐỜI PROJECT

**TL;DR**: Đi qua "1 ngày 24h" của project — bạn sẽ hiểu mọi tool kết nối ra sao trong thực tế.

## Bối cảnh
- Công ty: **ShopVN** (e-commerce)
- Pipeline: `etl_daily_orders` — sync orders mỗi đêm
- Source: MySQL (production), MongoDB (clickstream)
- Target: PostgreSQL warehouse + dashboards

---

## 02:00 — Airflow Scheduler Tỉnh Dậy

```
[Airflow Scheduler]
   ↓ Đọc DAG file etl_daily_orders.py
   ↓ Kiểm tra cron expression: "0 2 * * *" → khớp giờ hiện tại
   ↓ Tạo DagRun mới
   ↓ Queue task đầu tiên: extract_mysql
```

**Tool active**: Airflow Scheduler
**Output**: Task `extract_mysql` được đưa vào queue.

---

## 02:01 — Task Extract Bắt Đầu

```python
# DAG snippet
extract_mysql = PythonOperator(
    task_id='extract_mysql',
    python_callable=extract_orders_from_mysql
)
```

```
[Airflow Executor]
   ↓ Pick up task từ queue
   ↓ Spawn worker chạy Python function
   ↓ Function: kết nối MySQL → SELECT * FROM orders WHERE updated_at > yesterday
   ↓ Lưu kết quả vào CSV/Parquet tạm
```

**OpenLineage hook auto-emit**:
```json
{
  "eventTime": "2026-06-13T02:01:15Z",
  "eventType": "START",
  "job": {"namespace": "airflow", "name": "etl_daily_orders.extract_mysql"},
  "inputs": [{"namespace": "mysql://prod", "name": "orders"}],
  "outputs": []
}
```

→ Event gửi đến **Marquez**.

---

## 02:05 — Load Vào PostgreSQL (Bronze layer)

```
[Airflow]
   ↓ Task load_to_bronze
   ↓ COPY CSV → postgres.raw.raw_orders
   ↓ ~50,000 rows
```

**Sau khi task hoàn thành**:

OpenLineage emit lại với `eventType: COMPLETE` + facets về row count.

Marquez UI giờ sẽ thấy:
```
mysql://prod.orders → airflow.extract_mysql → postgres://dw.raw.raw_orders
```

---

## 02:10 — Quality Gate đầu tiên (Great Expectations)

```python
# Task tiếp theo
quality_check_bronze = PythonOperator(
    task_id='quality_check_bronze',
    python_callable=run_ge_suite_on_bronze
)
```

Great Expectations chạy suite `raw_orders_suite`:
```
✓ expect_table_row_count_to_be_between(40000, 60000)  → 50,247 ✅
✓ expect_column_values_to_not_be_null('order_id')      → 100% ✅
✓ expect_column_values_to_be_unique('order_id')        → 0 dup ✅
✓ expect_column_values_to_match_regex('email', ...)    → 99.8% ✅
⚠ expect_column_values_to_be_between('amount', 1000, 1e9) → 47 violations
```

**Result**: WARNING (không CRITICAL). DAG tiếp tục.

Metrics export ra Prometheus:
```
data_quality_check_total{table="raw_orders", status="pass"} 4
data_quality_check_total{table="raw_orders", status="warn"} 1
data_freshness_seconds{table="raw_orders"} 600
```

---

## 02:15 — dbt Transformation Bắt Đầu (Bronze → Silver)

```
[Airflow] triggers `dbt run --select staging`
```

dbt build các models staging:
```
1. stg_orders.sql      (clean raw_orders)
2. stg_users.sql       (clean raw_users)
3. stg_products.sql    (clean raw_products)
```

Mỗi model:
- dbt compute dependencies (lineage)
- Generate SQL từ Jinja template
- Execute SQL trên PostgreSQL
- Emit OpenLineage event

Marquez UI cập nhật:
```
raw_orders → stg_orders
raw_users → stg_users
raw_products → stg_products
```

---

## 02:25 — dbt Tests Chạy

```
[dbt test --select staging]

✓ stg_orders.order_id     unique         ✅
✓ stg_orders.order_id     not_null       ✅
✓ stg_orders.status       accepted_values ✅
✗ stg_orders.amount       positive_value FAIL → 3 rows have negative amount
```

→ dbt test fail!

**Airflow task fails** → trigger:
1. **Alertmanager** fires alert (severity: high)
2. **Slack** notification: "dbt test failed for stg_orders.amount"
3. Downstream tasks BLOCKED

**On-call engineer** check Slack lúc 02:26:
- Mở Marquez → trace ngược lineage
- Thấy bug ở source: API tỷ giá trả negative
- Fix → re-run pipeline

---

## 02:45 — Tiếp tục (Sau khi fix) — Silver → Gold

dbt run các marts:
```
1. dim_users.sql         (dimension table)
2. dim_products.sql
3. fct_orders.sql        (fact table)
4. mart_revenue.sql      (final dashboard table)
```

Lineage graph trong Marquez giờ là:
```
mysql.orders ─┐
              ├─► raw_orders ─► stg_orders ─┐
mysql.users ──┘                              ├─► fct_orders ─► mart_revenue
              ┌─► raw_users ─► stg_users ───┘
mysql.products ┘
              └─► raw_products ─► stg_products ─► dim_products
```

---

## 03:00 — Great Expectations Suite Chính

Chạy suite trên `fct_orders` và `mart_revenue`:
```
✓ unique(order_id, customer_id)
✓ amount > 0
✓ status IN (valid_statuses)
✓ created_at NOT NULL
✓ row_count between 40k-60k
✓ revenue total within 3-sigma of historical
```

All pass ✅

---

## 03:05 — Elementary Anomaly Detection

Elementary chạy:
```
- Volume anomaly check on all marts
  → mart_revenue row count: 47,234 (z-score: 0.3) → NORMAL
  
- Distribution check
  → amount distribution: KL divergence 0.02 → NORMAL
  
- Freshness check  
  → mart_revenue updated 5 min ago → HEALTHY
```

Elementary cập nhật bảng `elementary.alerts_anomaly_detection`.

Streamlit dashboard refresh (xem được tại `localhost:8501`).

---

## 03:10 — Prometheus Scrape Metrics

Prometheus mỗi 15s đi qua các exporters:
```
- Airflow exporter → pipeline durations, success rates
- Custom exporter → data quality metrics  
- Node exporter → CPU, RAM, disk
- PostgreSQL exporter → query stats, connections
```

Metrics tích lũy trong time-series DB.

---

## 03:15 — Grafana Dashboards Sẵn Sàng

Khi sáng người dùng mở Grafana (`localhost:3000`):

**Dashboard 1: Data Health Overview**
```
Total tables: 127      Healthy: 124 🟢   Issues: 3 🟡

SLA compliance: 97.6% ↑
Quality score: 99.2%
Pipeline duration: 1h 12m (vs 1h 08m avg)
```

**Dashboard 2: Lineage Quick View**
- Click vào table → opens Marquez

**Dashboard 3: Alert History**
- Sự cố lúc 02:25 (amount negative) — resolved 02:42

---

## 06:00 — Marketing Team Check Dashboard

Marketing analyst mở dashboard, query:
```sql
SELECT * FROM mart_revenue WHERE day = CURRENT_DATE - 1
```

Số liệu hiển thị có **Trust Badge**: 
```
✓ Data freshness: updated 02:50
✓ Quality: 99.2%
✓ Source verified: 3 upstream tables OK
✓ Lineage: traced
```

→ Analyst tin tưởng số liệu, dùng cho weekly meeting.

---

## 08:00 — CEO Opens Executive Dashboard

CEO mở app dashboard:
- Số liệu real-time
- Trust badge xanh
- Không cần nhắn data team "đúng chưa"

---

## 14:30 — Backend Team Deploy Mới

Backend team release v3.2 → thêm cột `payment_provider` vào `orders`.

**Schema drift detected**:
```
[Great Expectations next run at 15:00]
⚠ Schema change in raw_orders:
   New column: payment_provider (VARCHAR)
   
[Marquez lineage update]
- New column shown in graph
- Downstream models flagged for review
```

Alertmanager fires INFO-level alert (không CRITICAL):
```
🔔 Schema change detected — please verify downstream
```

Data engineer thấy alert, update dbt models.

---

## 22:00 — Daily Quality Report Sent

End-of-day cron sends Slack message:
```
📊 ShopVN Data Health Report — 2026-06-13

✅ Pipelines: 47/47 successful
✅ SLA compliance: 99.4%
✅ Quality score: 98.7%
⚠ 1 schema drift detected (resolved)
⚠ 1 quality warning (47 amount outliers)

Top metrics:
• Revenue accuracy: 100% (cross-validated)
• Freshness: avg 12 min behind real-time
• MTTD (today): 47 seconds

Tomorrow: 4 critical pipelines scheduled.
```

---

## Tóm tắt: Tool nào làm gì trong vòng đời 1 ngày?

```
Airflow         → Điều phối toàn bộ
PostgreSQL      → Lưu data
dbt             → Biến đổi data
Great Expectations → Validate quality
Elementary      → Detect anomaly + dbt observability
OpenLineage     → Emit lineage events
Marquez         → Hiển thị lineage
Prometheus      → Thu thập metrics
Grafana         → Hiển thị metrics
Alertmanager    → Gửi alert
Slack           → Notify on-call
```

## Self-check Phần 7

🎯 Tự trả lời:

1. Khi Airflow trigger 1 task, OpenLineage làm gì?
2. Trong walkthrough, sự cố lúc 02:25 được detect bằng tool nào?
3. Khác biệt giữa dbt test và Great Expectations check trong workflow?
4. Prometheus lấy metrics bằng cách nào (pull/push)?
5. Khi schema thay đổi (cột mới), tool nào phát hiện?
6. Mỗi tool có vai trò gì trong incident response?
7. Lineage trong Marquez giúp gì khi debug?

**Bạn nên hiểu rằng**:
- Project không phải 10 tool rời rạc — tất cả phối hợp
- Mỗi event được track ở nhiều nơi (lineage, metrics, alerts)
- Khi 1 thứ sai → biết chính xác sai ở đâu

---

<a id="phần-8"></a>
# PHẦN 8: LỘ TRÌNH HỌC 12 TUẦN

**TL;DR**: Lộ trình từ 0 → hoàn thành project. Mỗi tuần 8-10 giờ học.

> 💡 **Chú thích**: Lộ trình giả định bạn đã biết tiếng Anh đọc hiểu cơ bản. Nếu chưa, cộng thêm 2-4 tuần học English for tech.

## Tuần 1: SQL Nâng Cao

**Mục tiêu**: Viết được query phức tạp với JOIN, GROUP BY, Window Functions, CTE.

### Topics
- JOINs (INNER, LEFT, RIGHT, FULL, CROSS)
- GROUP BY + HAVING + Aggregations
- Subqueries vs CTE (WITH)
- Window Functions (ROW_NUMBER, RANK, LAG, LEAD)
- CASE WHEN logic phức tạp

### Tài nguyên (FREE)
- 📺 Mode Analytics SQL Tutorial (interactive)
- 📺 SQLBolt.com — interactive
- 📚 PostgreSQL Tutorial (postgresqltutorial.com)
- 🎓 Mosh Hamedani — SQL Mastery on YouTube

### Bài tập
- Solve 50 problems trên LeetCode SQL (Easy + Medium)
- HackerRank SQL practice (Basic + Intermediate)

### "Done" criteria
- Viết được query 5+ JOINs trong < 10 phút
- Hiểu khi nào dùng CTE thay subquery
- Window functions thuộc nằm lòng

---

## Tuần 2: Python cho Data

**Mục tiêu**: Đủ Python để viết Airflow DAG và data scripts.

### Topics
- Cơ bản: variables, functions, classes
- Data structures: list, dict, set, tuple
- File I/O: đọc/ghi CSV, JSON
- Libraries quan trọng:
  - `pandas` (data manipulation)
  - `requests` (API calls)
  - `psycopg2` / `sqlalchemy` (PostgreSQL)
  - `pyyaml` (config files)
- Error handling: try/except
- List comprehension, lambda
- Virtual environment (venv, pip)

### Tài nguyên (FREE)
- 📺 Corey Schafer Python YouTube series
- 📚 "Automate the Boring Stuff with Python" (free online)
- 🎓 Real Python tutorials

### Bài tập
- Viết script lấy data từ API → save CSV → load PostgreSQL
- Build CLI tool đơn giản với argparse

### "Done" criteria
- Viết được class đơn giản
- Quen với pandas (read_csv, filter, groupby)
- Hiểu virtual environment + pip

---

## Tuần 3: Docker Basics

**Mục tiêu**: Hiểu container + chạy được multi-container app.

### Topics
- Container vs VM
- Dockerfile basics
- docker run, build, ps, logs, exec
- Volumes, networks
- Docker Compose (đa container)
- docker-compose.yml syntax

### Tài nguyên (FREE)
- 📺 TechWorld with Nana — Docker tutorial
- 📺 Network Chuck Docker basics
- 📚 Docker docs (official, đọc Getting Started)

### Bài tập
- Containerize 1 Python app đơn giản
- Chạy PostgreSQL trong container
- Compose 2 services: app + db

### "Done" criteria
- Tự viết Dockerfile cho Python app
- Hiểu volume khác bind mount
- `docker compose up` chạy 3+ services

---

## Tuần 4: PostgreSQL + Data Modeling

**Mục tiêu**: Cài + dùng PostgreSQL thành thạo, hiểu modeling cơ bản.

### Topics
- Cài PostgreSQL (Docker)
- psql CLI + DBeaver/pgAdmin
- DDL: CREATE TABLE, INDEX, VIEW
- DML: INSERT, UPDATE, DELETE
- Constraints: PRIMARY KEY, FOREIGN KEY, CHECK, NOT NULL
- Data modeling:
  - Normalization (1NF, 2NF, 3NF) — biết để hiểu
  - Star schema (fact + dimensions) — quan trọng cho warehouse
  - Slowly Changing Dimensions

### Tài nguyên
- 📺 Hussein Nasser — PostgreSQL channel
- 📚 The Data Warehouse Toolkit (Kimball) — chương 1-3
- 📚 PostgreSQL Tutorial

### Bài tập
- Design schema cho 1 e-commerce app (5+ tables)
- Build star schema cho analytics (1 fact, 3-4 dimensions)
- Practice JOIN, aggregation queries

### "Done" criteria
- Hiểu fact vs dimension
- Biết khi nào normalize, khi nào denormalize
- Viết được star schema từ requirement

---

## Tuần 5: Apache Airflow

**Mục tiêu**: Viết được DAG, hiểu scheduler, deploy production-ready.

### Topics
- DAG, Task, Operator
- Schedulers + cron expressions
- Common operators: Python, Bash, Postgres, Sensor
- TaskFlow API (Airflow 2.x style)
- XCom (truyền data nhỏ)
- Connections + Variables
- Best practices: idempotency, atomic tasks

### Tài nguyên
- 📺 Marc Lamberti YouTube (best on the planet)
- 🎓 Airflow Fundamentals course (free trên Astronomer Academy)
- 📚 Airflow docs

### Bài tập
- Build DAG đơn giản: extract → transform → load
- DAG với multiple paths (branching)
- DAG với sensor (đợi file xuất hiện)
- Trigger DAG khác từ DAG này

### "Done" criteria
- Viết được DAG 5+ tasks với dependencies
- Hiểu khác biệt schedule_interval và start_date
- Backfill được DAG cho data quá khứ

---

## Tuần 6: dbt

**Mục tiêu**: Build được dbt project hoàn chỉnh từ raw → marts.

### Topics
- dbt init project
- Models: staging, intermediate, marts
- Sources + ref()
- Tests (built-in + custom)
- Materialization: view, table, incremental
- Jinja templating
- Macros (reusable SQL)
- Documentation + dbt docs

### Tài nguyên
- 🎓 dbt Learn (FREE, official, có certificate)
- 📺 dbt YouTube channel
- 📚 dbt docs

### Bài tập
- Build dbt project với 3 layers (staging, intermediate, marts)
- Implement star schema bằng dbt
- Viết custom test
- Generate + serve dbt docs

### "Done" criteria
- dbt project có 10+ models hoạt động
- Pass `dbt test` toàn bộ
- Documentation đầy đủ
- Hiểu khi nào dùng materialization nào

---

## Tuần 7: Great Expectations

**Mục tiêu**: Tích hợp data quality vào pipeline.

### Topics
- DataContext + datasource setup
- Expectations (50+ built-in)
- Suites + Checkpoints
- Profiling (auto-generate expectations)
- Data Docs
- Integration với Airflow

### Tài nguyên
- 📚 Great Expectations docs (đọc Getting Started)
- 📺 Calogica YouTube tutorials

### Bài tập
- Setup GE cho project dbt từ tuần 6
- Viết suite cho 3 bảng quan trọng
- Tích hợp vào Airflow DAG
- Trigger alert khi fail

### "Done" criteria
- 3 suites đang chạy
- Tích hợp vào Airflow
- Data Docs HTML tự sinh

---

## Tuần 8: OpenLineage + Marquez

**Mục tiêu**: Track lineage end-to-end.

### Topics
- OpenLineage spec (đọc qua)
- Setup Marquez (Docker)
- Tích hợp Airflow + OpenLineage
- Tích hợp dbt + OpenLineage (dbt-ol)
- Marquez UI

### Tài nguyên
- 📚 openlineage.io docs
- 📺 Marquez project channel
- 🎓 OpenLineage workshop

### Bài tập
- Setup Marquez container
- Enable OpenLineage trong Airflow
- Chạy dbt với `dbt-ol run`
- Verify lineage trong Marquez UI

### "Done" criteria
- Marquez UI hiển thị graph đúng
- Lineage cover toàn bộ pipeline
- Hiểu Job, Run, Dataset, Facet

---

## Tuần 9: Prometheus + Grafana

**Mục tiêu**: Build monitoring dashboard.

### Topics
- Prometheus concepts (pull model, metrics, labels)
- PromQL basics
- Exporters (node, postgres, custom)
- Grafana setup
- Dashboard panels
- Alertmanager + Slack integration

### Tài nguyên
- 📺 TechWorld with Nana — Prometheus + Grafana
- 📚 Prometheus docs
- 🎓 Grafana University (free)

### Bài tập
- Setup Prometheus + Grafana
- Scrape Airflow + dbt metrics
- Build 2 dashboards
- Configure alert → Slack

### "Done" criteria
- 2 dashboards có ý nghĩa
- 3 alert rules đang hoạt động
- Slack nhận được test alert

---

## Tuần 10-11: Build Project End-to-End

**Mục tiêu**: Tích hợp tất cả thành 1 project hoàn chỉnh.

### Tuần 10: Integration
- Setup docker-compose với tất cả services
- Build 1 pipeline hoàn chỉnh (E2E)
- Generate synthetic data (Faker)
- Run + verify

### Tuần 11: Polish + Incident Simulation
- Build "chaos monkey" script inject lỗi
- Test detection của hệ thống
- Đo MTTD cho 6 scenarios
- Documentation đầy đủ

### Tài nguyên
- Tham khảo các open-source repos:
  - github.com/MarquezProject/marquez
  - github.com/elementary-data/elementary

---

## Tuần 12: Demo + Portfolio

**Mục tiêu**: Project sẵn sàng đưa lên CV.

### Activities
- Quay demo video 5 phút
- Viết blog post (Medium / dev.to)
- Push lên GitHub với README đẹp
- Post LinkedIn announce
- Update CV với project link

### Checklist hoàn thành
- [ ] README chi tiết với architecture diagram
- [ ] Setup instructions (1 lệnh start)
- [ ] Demo video upload YouTube
- [ ] Blog post explaining incidents detected
- [ ] LinkedIn post
- [ ] CV updated

---

## Lưu ý chung cho cả 12 tuần

⚠️ **Tránh các bẫy thường gặp**:

1. **Đừng học theory quá nhiều** → vừa học vừa làm
2. **Đừng tham nhiều tool** → master 1 cái rồi sang cái khác
3. **Đừng skip bài tập** → không làm = không học được
4. **Đừng giấu sai lầm** → ghi lại để học từ chúng
5. **Đừng so sánh với người khác** → mỗi người tốc độ khác nhau

💡 **Mẹo tăng tốc**:
- Pair với 1 buddy học cùng
- Tham gia communities (Discord, FB groups)
- Mỗi tuần share 1 thứ học được lên LinkedIn
- Code mỗi ngày 1-2h hơn 1 tuần 1 lần 10h

---

<a id="phần-9"></a>
# PHẦN 9: GLOSSARY — TỪ ĐIỂN A-Z

**TL;DR**: Tra cứu nhanh thuật ngữ. Sắp xếp alphabet.

| Thuật ngữ | Tiếng Việt / Giải thích ngắn | Phần tham chiếu |
|-----------|------------------------------|-----------------|
| **Airflow** | Tool điều phối pipeline (orchestrator) | 5.1 |
| **Alertmanager** | Tool xử lý + gửi alert đi Slack/Email | 5.9 |
| **Anomaly Detection** | Phát hiện giá trị bất thường so với lịch sử | 6.9 |
| **Backfill** | Chạy lại pipeline cho data quá khứ | 6.8 |
| **Batch** | Xử lý data theo lô (mỗi giờ/ngày) | 1.4 |
| **BigQuery** | Cloud warehouse của Google | 1.4 |
| **Bronze layer** | Tầng data raw, chưa xử lý | 6.5 |
| **CDC** | Change Data Capture — bắt thay đổi DB qua log | 6.2 |
| **Checkpoint** | (Great Expectations) Cấu hình chạy 1 suite | 5.4 |
| **Column-level lineage** | Lineage chi tiết tới từng cột | 6.10 |
| **Container** | Đơn vị đóng gói app trong Docker | 5.10 |
| **Cron expression** | Cú pháp lịch (vd: `0 2 * * *` = 2h sáng mỗi ngày) | 5.1 |
| **DAG** | Directed Acyclic Graph — 1 pipeline trong Airflow | 5.1 |
| **Data Contract** | Hợp đồng schema + semantic giữa producer-consumer | 6.3 |
| **Data Lake** | Kho data thô, mọi loại file | 1.4 |
| **Data Warehouse** | Kho data đã structured cho analytics | 1.4 |
| **Database** | Nơi lưu data của app (OLTP) | 1.4 |
| **DataContext** | (Great Expectations) Object chính | 5.4 |
| **Data Docs** | (Great Expectations) HTML report tự sinh | 5.4 |
| **Dataset** | (OpenLineage) 1 bảng/file/topic | 5.5 |
| **dbt** | data build tool — transformation framework | 5.2 |
| **Distribution** | Phân phối giá trị trong cột | 3.3 |
| **Docker** | Tool containerization | 5.10 |
| **docker-compose** | Tool chạy nhiều container cùng lúc | 5.10 |
| **EDR** | Elementary Data Reliability CLI | 5.6 |
| **Elementary** | dbt observability tool | 5.6 |
| **ELT** | Extract → Load → Transform (transform trong warehouse) | 1.4 |
| **ETL** | Extract → Transform → Load (transform trước khi load) | 1.4 |
| **Executor** | (Airflow) Process chạy task thực sự | 5.1 |
| **Expectation** | (Great Expectations) 1 assertion về data | 5.4 |
| **Exporter** | (Prometheus) Process expose metrics để Prometheus scrape | 5.7 |
| **Facet** | (OpenLineage) Metadata phụ về Job/Run/Dataset | 5.5 |
| **Freshness** | Độ tươi của data (lần cuối update) | 3.3 |
| **Gold layer** | Tầng data sẵn cho dashboard/ML | 6.5 |
| **Grafana** | Tool visualization dashboard cho metrics | 5.8 |
| **Great Expectations** | Framework data quality testing | 5.4 |
| **Idempotency** | Chạy nhiều lần ra cùng kết quả | 6.4 |
| **Image** | (Docker) Template để tạo container | 5.10 |
| **Index** | Cấu trúc tăng tốc query trong DB | 5.3 |
| **IQR** | Interquartile Range — phương pháp detect outlier | 6.9 |
| **Isolation Forest** | ML algorithm cho anomaly detection | 6.9 |
| **Jinja** | Template language dbt dùng | 5.2 |
| **Job** | (OpenLineage) 1 quá trình biến đổi data | 5.5 |
| **Kafka** | Streaming platform (cho real-time data) | 1.4 |
| **Lakehouse** | Lake + Warehouse hybrid | 1.4 |
| **Lineage** | Dòng chảy data (cha-con giữa các bảng) | 3.3, 5.5 |
| **Marquez** | Implementation của OpenLineage standard | 5.5 |
| **Materialization** | (dbt) Cách build model: view, table, incremental | 5.2 |
| **Metadata** | Data về data (schema, owner, lineage) | 5.5 |
| **Metric** | (Prometheus) Số đo có tên + labels | 5.7 |
| **Model** | (dbt) 1 file SQL định nghĩa 1 bảng/view | 5.2 |
| **MTTD** | Mean Time To Detect | 6.7 |
| **MTTR** | Mean Time To Recover | 6.7 |
| **OLAP** | Online Analytical Processing | 1.4 |
| **OLTP** | Online Transaction Processing | 1.4 |
| **OpenLineage** | Standard mô tả lineage events | 5.5 |
| **Operator** | (Airflow) Loại task: Python, Bash, Postgres... | 5.1 |
| **Orchestrator** | Tool điều phối pipelines (Airflow là 1 ví dụ) | 5.1 |
| **Parquet** | Định dạng file columnar, hiệu quả cho analytics | 1.4 |
| **Pipeline** | Đường ống dẫn data qua các bước | 1.4 |
| **PostgreSQL** | RDBMS mã nguồn mở | 5.3 |
| **Prometheus** | Time-series DB + monitoring system | 5.7 |
| **PromQL** | Ngôn ngữ query Prometheus | 5.7 |
| **Pull model** | (Prometheus) Tool chủ động đến lấy metrics | 5.7 |
| **Push model** | Tool tự gửi metrics đi | 5.7 |
| **Quality Check** | Test xem data có đúng kỳ vọng không | 5.4 |
| **ref()** | (dbt) Hàm refer model khác | 5.2 |
| **Run** | (OpenLineage) 1 lần chạy của Job | 5.5 |
| **Schema** | Cấu trúc bảng (cột, kiểu) | 1.4 |
| **Schema drift** | Schema thay đổi không báo trước | 2.2 |
| **SCD** | Slowly Changing Dimensions | 6.1 |
| **Scheduler** | (Airflow) Process quyết định khi nào chạy DAG | 5.1 |
| **Scrape** | (Prometheus) Đi lấy metrics từ exporter | 5.7 |
| **Seed** | (dbt) CSV load thẳng vào warehouse | 5.2 |
| **Semantic drift** | Nghĩa của data thay đổi | 2.2 |
| **Silver layer** | Tầng data đã clean | 6.5 |
| **SLA** | Service Level Agreement — cam kết với customer | 6.6 |
| **SLI** | Service Level Indicator — số đo | 6.6 |
| **SLO** | Service Level Objective — mục tiêu nội bộ | 6.6 |
| **Snapshot** | (dbt) Mechanism track SCD Type 2 | 5.2 |
| **Snowflake** | Cloud data warehouse | 1.4 |
| **Source** | (dbt) Khai báo bảng raw | 5.2 |
| **Star schema** | Pattern modeling: 1 fact + nhiều dimensions | T4 |
| **Streaming** | Xử lý data real-time (vs batch) | 1.4 |
| **Suite** | (Great Expectations) Nhóm expectations cho 1 bảng | 5.4 |
| **Task** | (Airflow) 1 đơn vị công việc trong DAG | 5.1 |
| **Test** | (dbt) Kiểm tra data quality | 5.2 |
| **Time-series** | Dữ liệu theo thời gian | 5.7 |
| **Trust Badge** | UI element show quality score của dashboard | 4.x |
| **Volume** | (Docker) Lưu data persistent | 5.10 |
| **Volume (data)** | Khối lượng data (row count) | 3.3 |
| **XCom** | (Airflow) Truyền data nhỏ giữa tasks | 5.1 |
| **Z-score** | Số sigma xa trung bình | 6.9 |

---

<a id="phần-10"></a>
# PHẦN 10: FAQ — CÂU HỎI THƯỜNG GẶP

**TL;DR**: Câu hỏi fresher hay hỏi + câu trả lời thẳng thắn.

### Q1: Em nên học SQL hay Python trước?

**SQL trước**. Lý do:
- DE work phần lớn là SQL
- Python dễ học hơn sau khi đã có nền SQL
- Cảm giác "ra việc nhanh" hơn (query thấy kết quả ngay)

Lộ trình: 2 tuần SQL → 2 tuần Python → song song cả hai.

### Q2: dbt có cần thiết không nếu đã biết SQL?

**Có**, vì:
- dbt biến SQL từ "đống file rời rạc" thành "project có cấu trúc"
- Có dependency management, test, docs
- Industry standard — nhiều job require

Nhưng đừng học dbt khi SQL còn yếu.

### Q3: Khác biệt giữa Airflow và Cron là gì?

| | Cron | Airflow |
|---|------|---------|
| UI | Không | Có (đẹp) |
| Dependencies giữa jobs | Khó | Built-in |
| Retry on failure | Tự code | Built-in |
| Backfill | Khó | 1 lệnh |
| Monitoring | Không | Built-in |
| Phù hợp | 1-2 job đơn giản | 10+ jobs phụ thuộc |

→ Airflow đáng cho projects có >5 jobs.

### Q4: Em nên tự host hay dùng cloud?

**Học**: Tự host (Docker local) — hiểu sâu hơn.

**Production**: Dùng cloud nếu được:
- Airflow → Astronomer, MWAA (AWS), Composer (GCP)
- dbt → dbt Cloud
- Warehouse → Snowflake, BigQuery

Học cả hai trong 12 tuần là tốt.

### Q5: Project này có quá khó cho fresher không?

Honest answer: **Có** — nhưng đó là vẻ đẹp.

- Project này tương đương Mid-level Data Engineer thực thụ
- Hoàn thành = vượt qua phần lớn fresher khác
- Recruiter sẽ ấn tượng

Nếu thấy khó: làm subset trước:
- MVP: Airflow + PostgreSQL + dbt + Great Expectations (4 tools)
- V2: thêm Marquez + OpenLineage
- V3: thêm monitoring stack

### Q6: Em cần biết Spark không?

**Cho project này**: Không cần.

**Cho job DE thật**: Tùy:
- Công ty data nhỏ (<TB): không cần
- Big tech, fintech, telco: cần
- Streaming heavy: rất cần

Học Spark sau khi master 12 tuần này.

### Q7: Mất bao lâu để hoàn thành project?

| Tốc độ | Thời gian |
|--------|-----------|
| Full-time (8h/ngày) | 6-8 tuần |
| Part-time (3h/ngày) | 12-16 tuần |
| Weekend only | 6-9 tháng |

**Lộ trình 12 tuần** giả định 8-10 giờ/tuần.

### Q8: Em không giỏi tiếng Anh có làm được không?

**Được**, nhưng:
- 70% tài liệu DE chất lượng là English
- Documentation tools (Airflow, dbt) là English
- Investment vào English = ROI cao nhất

Strategy:
- Học English song song (TED talks về tech)
- Dùng tools dịch khi cần (DeepL > Google Translate)
- Tham gia Vietnamese DE communities (FB: "Data Engineer Việt Nam")

### Q9: Sau project này em có thể apply job gì?

Realistic targets:

| Position | Khả năng |
|----------|----------|
| **Junior Data Engineer** | Cao (project này quá đủ) |
| **Analytics Engineer** | Cao (focus dbt + warehouse) |
| **Data Analyst (technical)** | Rất cao |
| **Mid Data Engineer** | Vừa (cần thêm 1-2 năm exp) |
| **ML Engineer** | Thấp (cần ML background) |

Lương Việt Nam (2026 estimate):
- Junior: 15-25 triệu
- Mid: 30-50 triệu  
- Senior: 60-100 triệu+

### Q10: Em có thể skip phần nào để học nhanh hơn?

**Có thể skip nếu thiếu thời gian**:
- Elementary (đã có Great Expectations)
- Alertmanager (gửi Slack từ Python trực tiếp)
- Detailed dbt macros

**KHÔNG skip**:
- SQL + Python basics
- Airflow basics
- dbt project structure
- Quality testing concept
- Lineage concept

### Q11: Học xong rồi vẫn cảm thấy thiếu kinh nghiệm thật, làm sao?

Bình thường! Steps tiếp theo:
1. **Contribute open-source** (dbt-utils, Airflow plugins)
2. **Internship/freelance** (Topdev, Linkedin)
3. **Build 1 project khác** thêm vào portfolio
4. **Network**: Vietnam DE meetup, Discord groups
5. **Apply nhiều**: 50+ jobs để get 5 interviews

### Q12: Khi nào em biết mình đã "đủ" để apply?

Checkpoints:
- [ ] Project chạy end-to-end (demo được)
- [ ] Có thể giải thích từng tool trong 30 giây
- [ ] Trả lời được 5 incidents trong tài liệu này
- [ ] CV có project + GitHub link
- [ ] Đã làm mock interview với buddy

Đủ 5/5 → apply ngay.

---

<a id="bonus"></a>
# BONUS: TÀI NGUYÊN HỌC TẬP

## YouTube Channels (FREE, chất lượng)

### Tiếng Anh
- **Marc Lamberti** — Airflow chuyên sâu
- **TechWorld with Nana** — Docker, K8s, Prometheus
- **DataTalksClub** — courses + podcasts
- **Joe Reis** — Fundamentals of Data Engineering
- **Andreas Kretz** — Practical DE projects
- **Seattle Data Guy** — career advice
- **Darshil Parmar** — DE projects walkthroughs

### Tiếng Việt
- **Quân Phạm Data** (FB + YouTube) — DE basics
- **Codelearn** — basics
- (Cộng đồng VN còn nhỏ — chủ yếu xem English)

## Sách nên đọc

### Beginner
- **"Fundamentals of Data Engineering"** — Joe Reis & Matt Housley ⭐ (bible)
- **"Designing Data-Intensive Applications"** — Martin Kleppmann ⭐⭐ (deep dive)
- **"The Data Warehouse Toolkit"** — Kimball (modeling)

### Intermediate
- **"Data Pipelines Pocket Reference"** — James Densmore
- **"SQL Antipatterns"** — Bill Karwin

### Advanced
- **"Streaming Systems"** — Tyler Akidau
- **"Database Internals"** — Alex Petrov

## Communities

### Online
- **r/dataengineering** (Reddit, 100k+ members)
- **Locally Optimistic** (Slack community)
- **dbt Community** (Slack, 50k+ members)
- **Data Engineering Discord servers**

### Vietnam
- **Facebook Group**: "Data Engineer Việt Nam"
- **Vietnam DE Meetup** (HCM, HN)
- **VietAI Discord**

## Newsletters (FREE)

- **Data Engineering Weekly** (Ananth Packkildurai) ⭐
- **The Pragmatic Engineer** (broader tech)
- **SeattleDataGuy Newsletter**
- **Data Council**

## Hands-on Platforms

### Free
- **DataCamp** — has free trials
- **Coursera audit** (Andrew Ng, Google DE cert)
- **Kaggle** — datasets to practice
- **LeetCode SQL**

### Paid (worth it)
- **dbt Learn** — official, free actually
- **Udemy** — Marc Lamberti Airflow course (~$15 on sale)
- **DataExpert.io** — Zach Wilson bootcamp

## Practice Datasets

- **Kaggle** — đủ loại
- **NYC Taxi Trips** — classic, large
- **Stack Exchange dumps** — real-world messy data
- **Bird Open Data** — finance datasets
- **OpenStreetMap** — geospatial

---

# KẾT THÚC TÀI LIỆU

🎉 Chúc mừng bạn đã đọc đến cuối!

## Tóm tắt 10 điều quan trọng nhất

1. **Data Engineer xây hệ thống dẫn data** từ source → warehouse → người dùng
2. **Silent data failure là kẻ thù lớn nhất** — data sai nhưng không ai biết
3. **Data Observability có 5 trụ cột**: Freshness, Distribution, Volume, Schema, Lineage
4. **Project có 4 tầng**: Orchestration, Storage+Transform, Observability, Monitoring
5. **10 tools, mỗi tool 1 vai trò** — không chồng chéo
6. **OpenLineage là standard, Marquez là implementation** — phân biệt
7. **Great Expectations + dbt tests + Elementary** = 3 lớp quality check
8. **Idempotency là nguyên tắc vàng** của DE
9. **MTTD < 1 phút là mục tiêu** của project
10. **Học bằng làm > học bằng đọc** — code mỗi ngày

## Bước tiếp theo của bạn

Thay vì đọc tiếp tài liệu khác, hãy:

1. **Hôm nay**: Cài Docker, chạy `hello-world` container
2. **Cuối tuần này**: Start Tuần 1 — SQL practice
3. **Tháng này**: Hoàn thành Tuần 1-4
4. **3 tháng nữa**: Demo project trên LinkedIn

## Lời chúc

Bạn không cần phải biết hết. Bạn chỉ cần biết **đủ để bắt đầu**, rồi học thêm khi cần. Mọi senior DE bây giờ cũng từng là fresher như bạn.

> **"The best time to start was yesterday. The second best time is now."**

Chúc bạn thành công trên hành trình Data Engineer! 🚀

---

*Tài liệu được biên soạn cho mục đích học tập cá nhân. Cập nhật khi project tiến triển.*

*Phiên bản: 1.0 | Ngày: 2026-06-14*


