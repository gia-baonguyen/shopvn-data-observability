# HƯỚNG DẪN CHẠY PROJECT A-Z
## Co-pilot Guide cho người hoàn toàn mới

> **Bạn là ai?** Đang đọc project lần đầu, chưa biết Docker là gì cũng OK.
>
> **Sau khi đọc xong?** Bạn sẽ tự khởi động, verify, test chaos toàn bộ stack mà không cần Google.

> 💡 **Đọc cùng làm**. Mở doc này ở 1 màn hình, terminal ở màn hình khác. Mỗi bước có lệnh sẵn để copy-paste.

---

## MỤC LỤC

- [PHẦN 0: Đọc tài liệu này thế nào](#phần-0)
- [PHẦN 1: Trước khi bắt đầu](#phần-1) ⏱️ 10 phút
- [PHẦN 2: Khởi động Stack](#phần-2) ⏱️ 10-15 phút
- [PHẦN 3: Tải dữ liệu lần đầu (Seed)](#phần-3) ⏱️ 2 phút
- [PHẦN 4: Chạy dbt thủ công](#phần-4) ⏱️ 5 phút
- [PHẦN 5: Airflow UI lần đầu](#phần-5) ⏱️ 15 phút
- [PHẦN 6: Verify Lineage trong Marquez](#phần-6) ⏱️ 5 phút
- [PHẦN 7: Verify Metrics (Prometheus + Grafana)](#phần-7) ⏱️ 10 phút
- [PHẦN 8: Demo Chaos — Chứng minh giá trị](#phần-8) ⏱️ 15 phút
- [PHẦN 9: Khám phá dữ liệu với SQL](#phần-9) ⏱️ 10 phút
- [PHẦN 10: Dọn dẹp & Reset](#phần-10) ⏱️ 3 phút
- [PHẦN 11: Troubleshooting](#phần-11)
- [PHẦN 12: Bước tiếp theo](#phần-12)
- [Appendix A: Cheat Sheet 20 lệnh](#appendix-a)
- [Appendix B: Service & Port mapping](#appendix-b)
- [Appendix C: Kiến trúc 100 từ](#appendix-c)

**Tổng thời gian**: ~90-120 phút (lần đầu, bao gồm đọc giải thích)

---

<a id="phần-0"></a>
# PHẦN 0: ĐỌC TÀI LIỆU NÀY THẾ NÀO

## Doc này dành cho ai?

- ✅ Người **chưa từng chạy project Docker** đa container
- ✅ Người chưa hiểu Airflow / dbt / Prometheus là gì
- ✅ Người cần "ai đó cầm tay" qua từng bước
- ❌ Không dành cho người muốn deep-dive code (đọc HUONG_DAN_HOC_PROJECT.md)

## Quy ước ký hiệu trong tutorial

| Ký hiệu | Ý nghĩa |
|---------|---------|
| 🎯 | Mục tiêu của bước |
| ⏱️ | Thời gian ước tính |
| 📝 | Lệnh cần chạy (copy-paste) |
| 👀 | Bạn sẽ thấy gì (output mẫu) |
| ✅ | Verify thành công thế nào |
| ❌ | Nếu lỗi → cách fix |
| 💡 | Tại sao quan trọng / mẹo |
| ⚠️ | Cảnh báo / cẩn thận |

## Nếu kẹt ở bất kỳ bước nào

1. **Đọc lại phần ❌** của bước đó
2. **Tra Phần 11 (Troubleshooting)** ở cuối doc
3. **Mở [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md)** — có 10 issues đã document
4. **Copy error message** + Google
5. Vẫn không được → hỏi senior / community

## Quy tắc vàng

> 📌 **Không skip bước** dù thấy đơn giản. Mỗi bước có verify để đảm bảo bạn đúng hướng.

> 📌 **Đọc trước khi chạy lệnh**. Hiểu lệnh làm gì trước khi nhấn Enter.

---

<a id="phần-1"></a>
# PHẦN 1: TRƯỚC KHI BẮT ĐẦU (Pre-flight)

⏱️ **Thời gian**: 10 phút

🎯 **Mục tiêu**: Verify máy bạn đã đủ điều kiện để chạy project.

## 1.1 Project này làm gì? (3 câu)

ShopVN mô phỏng **data warehouse của 1 công ty thương mại điện tử**. Có 1 **pipeline** chạy mỗi đêm để lấy data từ source → biến đổi → tạo báo cáo. Project có thêm **observability** (giám sát chất lượng + lineage) để bắt lỗi dữ liệu trước khi chúng gây hậu quả.

💡 **Tại sao học**: Đây là kiến trúc data platform thực tế của các công ty trung & lớn.

## 1.2 Cài đặt cần thiết

### Bắt buộc

**1. Docker Desktop** (engine chạy containers)

- Tải về: https://www.docker.com/products/docker-desktop/
- Cài đặt với default options
- Sau khi cài, **mở Docker Desktop** và đợi icon trên taskbar chuyển xanh

**2. Terminal**

Trên Windows, bạn có 2 lựa chọn:
- **Git Bash** (Unix-like, tải tại https://git-scm.com/downloads)
- **PowerShell** (đã có sẵn trong Windows)

> 💡 Tutorial này sẽ đưa lệnh cho cả 2 khi syntax khác nhau.

### Optional (nên có)

**3. DBeaver Community** (UI để xem database)
- Tải: https://dbeaver.io/download/
- Miễn phí, đẹp hơn psql command-line

**4. VS Code** (xem code dbt, DAG)
- Tải: https://code.visualstudio.com/

## 1.3 Verify Docker đã cài

📝 **Lệnh**:
```bash
docker --version
docker compose version
```

👀 **Bạn sẽ thấy**:
```
Docker version 28.x.x, build xxxxxx
Docker Compose version v2.x.x
```

✅ **Verify**: Có 2 dòng output trên = OK.

❌ **Nếu lỗi**: `command not found` → Docker chưa cài hoặc chưa add vào PATH. Cài lại Docker Desktop và restart máy.

## 1.4 Verify Docker daemon đang chạy

📝 **Lệnh**:
```bash
docker info
```

👀 **Bạn sẽ thấy** (output dài, đoạn đầu):
```
Client:
 Version:    28.x.x
 Context:    desktop-linux
 ...
Server:
 Containers: 0
 Images: 0
 Server Version: ...
```

✅ **Verify**: Có cả "Client" và "Server" sections = Docker daemon đang chạy.

❌ **Nếu lỗi**: `error during connect: ... cannot find the file specified`
- Docker Desktop chưa start
- Mở Docker Desktop từ Start menu
- Đợi icon trên taskbar chuyển xanh (~30 giây)
- Chạy lại `docker info`

💡 **Tại sao cần check 2 lần**: Docker có client (CLI) và server (daemon). Client cài xong nhưng daemon có thể chưa chạy.

## 1.5 Kiểm tra ports trống

Project dùng 7 ports. Nếu port nào đó đã bị chiếm sẽ lỗi khi start.

📝 **Lệnh PowerShell** (chạy trong PowerShell, không phải Git Bash):
```powershell
$ports = 3000, 3030, 5000, 5432, 8082, 9090, 9093
foreach ($p in $ports) {
    $r = Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue | Where-Object {$_.State -eq 'Listen'}
    if ($r) { "Port $p : IN USE ❌" } else { "Port $p : FREE ✅" }
}
```

👀 **Bạn sẽ thấy**:
```
Port 3000 : FREE ✅
Port 3030 : FREE ✅
Port 5000 : FREE ✅
Port 5432 : FREE ✅
Port 8082 : FREE ✅
Port 9090 : FREE ✅
Port 9093 : FREE ✅
```

✅ **Verify**: Tất cả 7 ports đều FREE.

❌ **Nếu có port IN USE**:
- Port 3000 IN USE: thường là dev server React đang chạy → tắt
- Port 5432 IN USE: PostgreSQL đã cài local → tắt service hoặc đổi port project
- Port 8082 IN USE: đổi port trong [docker-compose.yml](docker-compose.yml)
- Khác: tìm process chiếm port bằng `netstat -ano | findstr :PORT_NUMBER`

## 1.6 Mở Terminal tại thư mục project

📝 **Git Bash**:
1. Mở Windows Explorer, vào `e:\Desktop\project`
2. Right-click khoảng trống → "Git Bash Here"
3. Verify: `pwd` → in ra `/e/Desktop/project`

📝 **PowerShell**:
1. Mở PowerShell từ Start menu
2. `cd e:\Desktop\project`
3. Verify: `pwd` → in ra `Path: E:\Desktop\project`

✅ **Verify**: Terminal nằm trong thư mục project.

> 📌 **Từ giờ tất cả lệnh giả định bạn đang ở thư mục này.**

## Self-check Phần 1

Hoàn thành Phần 1 khi bạn:
- [ ] `docker --version` chạy được
- [ ] `docker info` show cả Client + Server
- [ ] 7 ports FREE
- [ ] Terminal đang ở `e:\Desktop\project`

→ Sang Phần 2.

---

<a id="phần-2"></a>
# PHẦN 2: KHỞI ĐỘNG STACK

⏱️ **Thời gian**: 10-15 phút lần đầu (vì pull images + pip install), 1-2 phút lần sau.

🎯 **Mục tiêu**: Khởi động 10 services bằng 1 lệnh.

## 2.1 Tổng quan 10 services sẽ start

| # | Service | Mục đích | Port host |
|---|---------|----------|-----------|
| 1 | **postgres** | Database (lưu data + metadata) | 5432 |
| 2 | **airflow-init** | Khởi tạo Airflow DB (chạy 1 lần) | - |
| 3 | **airflow-webserver** | UI Airflow | 8082 |
| 4 | **airflow-scheduler** | Background scheduler | - |
| 5 | **dbt** | Container chạy dbt | - |
| 6 | **marquez** | Lineage server | 5000 |
| 7 | **marquez-web** | Lineage UI | 3000 |
| 8 | **prometheus** | Metrics DB | 9090 |
| 9 | **grafana** | Dashboards | 3030 |
| 10 | **alertmanager** | Alert routing | 9093 |
| 11 | **postgres-exporter** | Export PG metrics | 9187 |

💡 11 containers nhưng airflow-init chỉ chạy 1 lần rồi exit, nên thực tế 10 service active.

## 2.2 Lệnh khởi động

📝 **Lệnh**:
```bash
docker compose up -d
```

**Lệnh này làm gì?**
- `docker compose` = đọc file `docker-compose.yml` trong thư mục hiện tại
- `up` = bật tất cả services định nghĩa trong file
- `-d` = "detached" mode (chạy nền, không chiếm terminal)

⏱️ **Lần đầu mất 5-10 phút** vì:
- Docker phải **pull images** (tải image từ internet, ~5GB)
- Marquez chạy database **migration**

✅ **Verify lệnh thành công**:
```
[+] Running 11/11
 ✔ Container shopvn-postgres         Started
 ✔ Container shopvn-marquez          Started
 ✔ Container shopvn-airflow-init     Exited (đúng rồi, init xong là exit)
 ...
```

❌ **Nếu lỗi "port already allocated"**: Xem Phần 11.1.

## 2.3 Đợi Airflow ready (quan trọng nhất)

Airflow KHÁC các services khác — sau khi container start, nó cần **5-10 phút** để **pip install Python packages** trước khi UI mở được.

📝 **Lệnh check Airflow ready** (Git Bash):
```bash
until curl -sf -u admin:admin http://localhost:8082/health > /dev/null 2>&1; do
    echo "Airflow chưa ready, đợi 10s..."
    sleep 10
done
echo "✅ Airflow ready!"
```

📝 **PowerShell version**:
```powershell
$pair = "admin:admin"
$creds = [System.Convert]::ToBase64String([System.Text.Encoding]::ASCII.GetBytes($pair))
$headers = @{ Authorization = "Basic $creds" }
do {
    try {
        $r = Invoke-WebRequest -Uri "http://localhost:8082/health" -Headers $headers -UseBasicParsing -ErrorAction Stop
        Write-Output "✅ Airflow ready!"
        break
    } catch {
        Write-Output "Airflow chưa ready, đợi 10s..."
        Start-Sleep -Seconds 10
    }
} while ($true)
```

👀 **Bạn sẽ thấy** (nhiều dòng "chưa ready" rồi cuối cùng):
```
Airflow chưa ready, đợi 10s...
Airflow chưa ready, đợi 10s...
... (vài phút)
✅ Airflow ready!
```

💡 **Tại sao chậm?**
- `_PIP_ADDITIONAL_REQUIREMENTS` trong docker-compose cài thêm 7 packages mỗi lần container start
- Production fix: build custom Airflow image (xem [docs/RUNTIME_NOTES.md #3](docs/RUNTIME_NOTES.md))
- Trong tutorial này: chấp nhận chậm, tiết kiệm setup time

## 2.4 Kiểm tra services up

📝 **Lệnh**:
```bash
docker compose ps
```

👀 **Bạn sẽ thấy** (bảng các containers):
```
NAME                       STATUS                   PORTS
shopvn-airflow-scheduler   Up 5 minutes             8080/tcp
shopvn-airflow-web         Up 5 minutes (healthy)   0.0.0.0:8082->8080/tcp
shopvn-alertmanager        Up 6 minutes             0.0.0.0:9093->9093/tcp
shopvn-dbt                 Up 6 minutes             
shopvn-grafana             Up 6 minutes             0.0.0.0:3030->3000/tcp
shopvn-marquez             Up 6 minutes             0.0.0.0:5000->5000/tcp
shopvn-marquez-web         Up 6 minutes             0.0.0.0:3000->3000/tcp
shopvn-pg-exporter         Up 6 minutes             0.0.0.0:9187->9187/tcp
shopvn-postgres            Up 6 minutes (healthy)   0.0.0.0:5432->5432/tcp
shopvn-prometheus          Up 6 minutes             0.0.0.0:9090->9090/tcp
```

✅ **Verify thành công**:
- Đếm: phải có **10 containers Up** (không tính airflow-init đã exit)
- `shopvn-postgres` có `(healthy)`
- `shopvn-airflow-web` có `(healthy)`

❌ **Nếu có container `Restarting`**:
```bash
docker logs shopvn-<tên-container> 2>&1 | tail -20
```
Đọc error message. Phổ biến:
- `password authentication failed for user "marquez"` → reset volume (xem 10.2)
- `port already in use` → đổi port

## 2.5 Test các URL chính

📝 **Lệnh** (Git Bash):
```bash
echo "Airflow:    $(curl -s -o /dev/null -w '%{http_code}' http://localhost:8082)"
echo "Marquez:    $(curl -s -o /dev/null -w '%{http_code}' http://localhost:3000)"
echo "Grafana:    $(curl -s -o /dev/null -w '%{http_code}' http://localhost:3030)"
echo "Prometheus: $(curl -s -o /dev/null -w '%{http_code}' http://localhost:9090)"
```

👀 **Bạn sẽ thấy**:
```
Airflow:    302
Marquez:    200
Grafana:    302
Prometheus: 302
```

✅ **Verify**: Tất cả phải là `200` hoặc `302` (redirect). Nếu `000` = service không lên.

## Self-check Phần 2

- [ ] `docker compose ps` show 10 containers Up
- [ ] Airflow health check pass
- [ ] curl 4 URLs đều trả về 200/302

→ Sang Phần 3.

---

<a id="phần-3"></a>
# PHẦN 3: TẢI DỮ LIỆU LẦN ĐẦU (Seed)

⏱️ **Thời gian**: 2 phút

🎯 **Mục tiêu**: Sinh dữ liệu giả lập cho 1000 users + 30 ngày đơn hàng vào warehouse.

## 3.1 Tại sao cần seed?

Warehouse hiện tại **trống** — chỉ có bảng (schema) nhưng không có data. Pipeline phải có dữ liệu để transform. Tutorial dùng **Python Faker** sinh data giả lập (fake nhưng giống thật).

💡 **Đời thực**: Production sẽ kết nối tới source thật (MySQL, MongoDB, API). Demo này mock bằng Faker.

## 3.2 Lệnh seed

📝 **Lệnh**:
```bash
docker exec shopvn-airflow-scheduler python /opt/airflow/data_generator/faker_shopvn.py \
    --users 1000 \
    --products 200 \
    --orders-per-day 500 \
    --days 30 \
    --host postgres
```

**Lệnh này làm gì?**
- `docker exec shopvn-airflow-scheduler` = chạy lệnh **bên trong container** `shopvn-airflow-scheduler`
- `python /opt/airflow/data_generator/faker_shopvn.py` = chạy script Python
- `--users 1000` = sinh 1000 users
- `--products 200` = 200 sản phẩm
- `--orders-per-day 500` = 500 đơn/ngày
- `--days 30` = trong 30 ngày qua
- `--host postgres` = connect tới container postgres (tên service)

→ Tổng cộng: **1000 users + 200 products + 15000 orders**.

⏱️ Mất ~30-60 giây.

👀 **Bạn sẽ thấy**:
```
[*] Connecting to PostgreSQL at postgres:5432...
[*] Generating 1000 users...
    → 1000 users inserted
[*] Generating 200 products...
    → 200 products inserted
[*] Generating orders (500/day × 30 days)...
    → 15000 orders inserted
[✓] Done!
```

✅ **Verify**: Có `[✓] Done!` cuối cùng.

❌ **Nếu lỗi `connection refused`**: PostgreSQL chưa ready. Đợi 10s rồi chạy lại.

## 3.3 Verify dữ liệu trong DB

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
SELECT 'users' AS bang, COUNT(*) AS so_dong FROM raw.raw_users
UNION ALL SELECT 'products', COUNT(*) FROM raw.raw_products
UNION ALL SELECT 'orders', COUNT(*) FROM raw.raw_orders;
"
```

**Lệnh này làm gì?**
- `docker exec shopvn-postgres` = chạy trong container postgres
- `psql` = PostgreSQL CLI
- `-U postgres` = username
- `-d warehouse` = database
- `-c "..."` = câu SQL cần chạy

👀 **Bạn sẽ thấy**:
```
   bang   | so_dong
----------+---------
 users    |    1000
 products |     200
 orders   |   15000
(3 rows)
```

✅ **Verify**: 3 con số đúng: 1000, 200, 15000.

## 3.4 Xem mẫu 1 dòng để biết data như thế nào

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
SELECT user_id, email, full_name, country, tier
FROM raw.raw_users LIMIT 3;
"
```

👀 **Bạn sẽ thấy** (Faker sinh tên Việt Nam vì locale `vi_VN`):
```
 user_id |        email         |    full_name     | country |  tier
---------+----------------------+------------------+---------+--------
       1 | nguyen.van.a@a.com   | Nguyễn Văn A     | VN      | bronze
       2 | tran.thi.b@b.com     | Trần Thị Bích    | VN      | silver
       3 | le.thanh.c@c.com     | Lê Thành C       | VN      | gold
(3 rows)
```

💡 Có thể tên hơi "lạ" — Faker dùng template tiếng Việt nhưng combine ngẫu nhiên.

## 3.5 Hiểu cấu trúc 4 tầng data

```
[Source giả lập] (Faker sinh)
       ↓
┌─────────────────────────────────────┐
│ TẦNG 1: raw schema (Bronze)         │ ← Hiện tại CHỈ có ở đây
│ raw_users, raw_products, raw_orders │
└─────────────────────────────────────┘
       ↓ dbt run (chưa chạy)
┌─────────────────────────────────────┐
│ TẦNG 2: marts_staging (Silver)      │ ← Sẽ tạo ở Phần 4
│ stg_users, stg_products, stg_orders │
└─────────────────────────────────────┘
       ↓ dbt run
┌─────────────────────────────────────┐
│ TẦNG 3: marts_marts (Gold)          │ ← Sẽ tạo ở Phần 4
│ dim_users, fct_orders, mart_revenue │
└─────────────────────────────────────┘
       ↓
[Dashboards, ML models, APIs]
```

💡 **Medallion architecture**: pattern phổ biến của Databricks. Mỗi tầng nâng cấp chất lượng data.

## Self-check Phần 3

- [ ] Seed script chạy `[✓] Done!`
- [ ] Verify SQL show 1000 + 200 + 15000
- [ ] Hiểu raw → staging → marts là gì

→ Sang Phần 4.

---

<a id="phần-4"></a>
# PHẦN 4: CHẠY DBT THỦ CÔNG

⏱️ **Thời gian**: 5 phút

🎯 **Mục tiêu**: Transform data từ raw → staging → marts bằng dbt, hiểu output dbt.

## 4.1 Tại sao chạy dbt thủ công TRƯỚC khi dùng Airflow?

3 lý do:
1. **Verify connection** dbt ↔ PostgreSQL trước (nếu sai thì Airflow cũng sai)
2. **Cài dbt packages** một lần đầu (`dbt deps`)
3. **Hiểu output dbt** — sau này Airflow chạy giống vậy, biết đọc log

## 4.2 Cài dbt packages

dbt packages là các module Python/SQL từ community, project dùng:
- `dbt_utils` — utilities helper
- `dbt_expectations` — test phong phú hơn dbt mặc định

📝 **Lệnh**:
```bash
docker exec shopvn-dbt dbt deps --profiles-dir /usr/app/dbt
```

**Lệnh này làm gì?**
- `docker exec shopvn-dbt` = chạy trong container dbt
- `dbt deps` = install packages liệt kê trong `packages.yml`
- `--profiles-dir` = đường dẫn file `profiles.yml` (kết nối DB)

👀 **Bạn sẽ thấy**:
```
Installing dbt-labs/dbt_utils
Installed from version 1.1.1
Installing calogica/dbt_expectations
Installed from version 0.10.3
Installing calogica/dbt_date
Installed from version 0.10.1
```

✅ **Verify**: 3 packages installed.

## 4.3 dbt run — Build models

📝 **Lệnh**:
```bash
docker exec shopvn-dbt dbt run --profiles-dir /usr/app/dbt
```

**Lệnh này làm gì?**
- Đọc tất cả file `.sql` trong `dbt/models/`
- Mỗi file = 1 model = 1 bảng/view
- Build theo thứ tự dependency (xác định bằng `ref()`)

⏱️ Mất ~5 giây cho 6 models.

👀 **Bạn sẽ thấy**:
```
Found 6 models, 42 tests, 3 sources, 0 exposures, 0 metrics, 782 macros

Concurrency: 4 threads (target='dev')

1 of 6 START sql view model marts_staging.stg_orders     [RUN]
2 of 6 START sql view model marts_staging.stg_products   [RUN]
3 of 6 START sql view model marts_staging.stg_users      [RUN]
1 of 6 OK created sql view model marts_staging.stg_orders     [CREATE VIEW in 0.23s]
2 of 6 OK created sql view model marts_staging.stg_products   [CREATE VIEW in 0.23s]
3 of 6 OK created sql view model marts_staging.stg_users      [CREATE VIEW in 0.23s]
4 of 6 START sql table model marts_marts.dim_users       [RUN]
5 of 6 START sql table model marts_marts.fct_orders      [RUN]
4 of 6 OK created sql table model marts_marts.dim_users      [SELECT 1000 in 0.29s]
5 of 6 OK created sql table model marts_marts.fct_orders     [SELECT 15000 in 0.30s]
6 of 6 START sql table model marts_marts.mart_revenue_daily [RUN]
6 of 6 OK created sql table model marts_marts.mart_revenue_daily [SELECT 2402 in 0.12s]

Done. PASS=6 WARN=0 ERROR=0 SKIP=0 TOTAL=6
```

**Cách đọc output**:
- **`view`** = staging layer (không tốn storage, refresh nhanh)
- **`table`** = marts layer (lưu thật, query nhanh)
- **`SELECT 1000`** = số rows được tạo
- **`PASS=6`** = 6 models đều build OK

✅ **Verify**: `Done. PASS=6 WARN=0 ERROR=0`

❌ **Nếu `ERROR`**:
- Đọc error message phía trên (Python style traceback)
- Phổ biến: SQL syntax error, hoặc bảng source không tồn tại

## 4.4 dbt test — Chạy data quality tests

📝 **Lệnh**:
```bash
docker exec shopvn-dbt dbt test --profiles-dir /usr/app/dbt
```

**Lệnh này làm gì?**
- Đọc các tests trong `schema.yml` và `tests/`
- Mỗi test = 1 câu SQL — fail nếu có rows vi phạm

👀 **Bạn sẽ thấy** (output dài):
```
Found 6 models, 42 tests

Running 42 tests

1 of 42 START test accepted_values_stg_orders_status   [RUN]
1 of 42 PASS accepted_values_stg_orders_status          [PASS in 0.09s]
2 of 42 START test not_null_stg_orders_amount          [RUN]
2 of 42 PASS not_null_stg_orders_amount                 [PASS in 0.09s]
...
42 of 42 PASS unique_stg_users_user_id                 [PASS in 0.07s]

Done. PASS=42 WARN=0 ERROR=0 SKIP=0 TOTAL=42
```

✅ **Verify**: `PASS=42 WARN=0 ERROR=0`.

💡 **Các loại test bạn vừa chạy**:
- **`unique`**: cột phải unique (vd: user_id)
- **`not_null`**: cột không được NULL
- **`accepted_values`**: cột chỉ chứa giá trị trong list (vd: status ∈ {paid, shipped, ...})
- **`relationships`**: foreign key consistency
- **`dbt_utils.expression_is_true`**: custom expression (vd: amount > 0)

## 4.5 Verify marts có data

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
SELECT order_date, country, user_tier,
       total_orders, revenue, avg_order_value
FROM marts_marts.mart_revenue_daily
ORDER BY order_date DESC, revenue DESC
LIMIT 5;
"
```

👀 **Bạn sẽ thấy**:
```
 order_date | country | user_tier | total_orders |    revenue    | avg_order_value
------------+---------+-----------+--------------+---------------+-----------------
 2026-06-14 | VN      | bronze    |          100 |  159148061.00 | 1591480.61
 2026-06-14 | VN      | silver    |           81 |  114805786.00 | 1417355.38
 2026-06-14 | VN      | gold      |           28 |   45752514.00 | 1634018.36
 2026-06-14 | VN      | platinum  |           16 |   21430575.00 | 1339410.94
 2026-06-13 | VN      | bronze    |           87 |  138291029.00 | 1589552.06
(5 rows)
```

✅ **Verify**: Có 5 dòng output với revenue dương.

💡 **Đây chính là bảng cuối cùng** dashboard sẽ dùng. Phần 9 sẽ query thêm nhiều thứ thú vị từ data này.

## Self-check Phần 4

- [ ] `dbt deps` cài 3 packages
- [ ] `dbt run` show PASS=6
- [ ] `dbt test` show PASS=42
- [ ] Query mart_revenue_daily ra số dương

→ Sang Phần 5 — Airflow UI lần đầu (vui nhất!)

---

<a id="phần-5"></a>
# PHẦN 5: AIRFLOW UI LẦN ĐẦU

⏱️ **Thời gian**: 15 phút

🎯 **Mục tiêu**: Mở Airflow UI, hiểu DAG là gì, trigger DAG manual, theo dõi 7 tasks chạy.

## 5.1 Mở Airflow UI

📝 **Mở browser**: http://localhost:8082

👀 **Bạn sẽ thấy** trang login:
```
┌──────────────────────────────────┐
│        ✈️  Airflow               │
│                                  │
│   Username: [        ]           │
│   Password: [        ]           │
│                                  │
│         [  Sign In  ]            │
└──────────────────────────────────┘
```

📝 **Đăng nhập**:
- Username: `admin`
- Password: `admin`

❌ **Nếu không vào được login page**: Airflow web chưa ready. Đợi 1 phút rồi refresh.

❌ **Nếu login fail 401**: Container `airflow-init` chưa chạy xong. Xem Phần 11.2.

## 5.2 Tour UI — Trang DAGs

Sau khi login, bạn ở trang **DAGs**:

```
┌─────────────────────────────────────────────────────────────┐
│ DAGs                                          [Add ▼]       │
├─────────────────────────────────────────────────────────────┤
│ [⏸] etl_daily_orders     Owner: data-team   Schedule: 0 2 * * *
│ [⏸] initial_seed          Owner: airflow     Schedule: None
└─────────────────────────────────────────────────────────────┘
```

Mỗi dòng = 1 **DAG** (Directed Acyclic Graph) = 1 pipeline.

**Cột quan trọng**:
- **Toggle** (⏸/▶): Pause / Active
- **DAG Name**: tên pipeline
- **Owner**: ai sở hữu
- **Schedule**: lịch chạy (cron)
- **Runs** (cột bên phải): lịch sử runs

💡 **Cron `0 2 * * *`**: nghĩa là chạy lúc 2:00 AM mỗi ngày.

## 5.3 Unpause DAG

DAGs mặc định **paused** (⏸) để tránh chạy ngoài ý muốn. Cần unpause để trigger.

📝 **Click vào toggle ⏸** bên trái `etl_daily_orders`.

👀 **Sẽ chuyển thành ▶** (màu xanh).

💡 **Tại sao paused mặc định?** Tránh production accidentally trigger khi deploy.

## 5.4 Khám phá DAG: Click vào tên `etl_daily_orders`

👀 **Bạn sẽ thấy nhiều tabs**:
```
[Grid] [Graph] [Calendar] [Task Duration] [Code] [Audit Log] [Dataset View]
```

**Click vào tab `Graph`** → thấy sơ đồ tasks:

```
┌──────────────┐
│ generate_data │
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│ dbt_run_staging  │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ dbt_test_staging │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ dbt_run_marts    │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│ dbt_test_marts   │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│  ge_validate     │
└──────┬───────────┘
       │
       ▼
┌──────────────────┐
│  log_success     │
└──────────────────┘
```

7 tasks chạy tuần tự. Mỗi ô = 1 task. Hiện tại tất cả màu **trắng/xám** (chưa chạy).

## 5.5 Trigger DAG manual

📝 **Bước 1**: Click nút **▶ Trigger DAG** (góc trên bên phải, hình tam giác xanh).

👀 **Dialog popup**:
```
┌────────────────────────────────┐
│ Trigger DAG: etl_daily_orders  │
│                                │
│ Logical Date: [now]            │
│ Run ID: [auto]                 │
│ Configuration JSON: [{}]       │
│                                │
│   [Cancel]      [Trigger]      │
└────────────────────────────────┘
```

📝 **Bước 2**: Click **Trigger** (giữ nguyên defaults).

👀 **Sẽ thấy 1 dot mới** ở Grid view (xem tab Grid). Pipeline đang chạy.

## 5.6 Theo dõi DAG chạy

Click tab **Graph** → refresh sau vài giây.

👀 **Bạn sẽ thấy màu sắc thay đổi**:
- **🟢 Xanh lá**: Success
- **🟡 Vàng**: Running
- **🔴 Đỏ**: Failed
- **⚪ Trắng**: Chưa chạy
- **🩷 Hồng**: Up for retry

**Thứ tự chạy** (mỗi task ~10-30 giây):
```
generate_data (10s) → dbt_run_staging (15s) → dbt_test_staging (5s)
   → dbt_run_marts (15s) → dbt_test_marts (5s)
   → ge_validate (10s) → log_success (3s)
```

⏱️ **Tổng**: ~60-90 giây.

✅ **Khi xong**: Tất cả 7 ô **🟢 xanh lá**.

## 5.7 Đọc log của 1 task

Click vào **1 ô task** (vd: `dbt_run_marts`) → popup hiện ra.

👀 **Click button `Log`** trong popup:

```
[2026-06-14 13:12:08] Running with dbt=1.7.4
[2026-06-14 13:12:08] Registered adapter: postgres=1.7.4
[2026-06-14 13:12:08] Found 6 models, 42 tests, 3 sources
...
[2026-06-14 13:12:08] OK created sql table model marts_marts.dim_users [SELECT 1000 in 0.29s]
[2026-06-14 13:12:08] OK created sql table model marts_marts.fct_orders [SELECT 15000 in 0.30s]
[2026-06-14 13:12:08] OK created sql table model marts_marts.mart_revenue_daily [SELECT 2402 in 0.12s]
[2026-06-14 13:12:08] Done. PASS=3 WARN=0 ERROR=0
```

✅ **Verify**: Cuối log có `Done. PASS=...` không có ERROR.

❌ **Nếu task đỏ (FAILED)**: Đọc log để xem error. Phần 11 có troubleshooting.

## 5.8 Verify DAG run thành công

Click tab **Grid** → sẽ thấy bar màu xanh đại diện cho run vừa rồi.

📝 **Hoặc dùng API** (check programmatically):
```bash
curl -s -u admin:admin "http://localhost:8082/api/v1/dags/etl_daily_orders/dagRuns?limit=1" \
  | python -c "import sys, json; r=json.load(sys.stdin)['dag_runs'][0]; print(f'State: {r[\"state\"]}')"
```

👀:
```
State: success
```

✅ **Verify**: `State: success`.

## 5.9 Hiểu mỗi task làm gì

| Task | Vai trò |
|------|---------|
| `generate_data` | Sinh thêm 500 đơn cho hôm qua (mô phỏng "data mới đến mỗi đêm") |
| `dbt_run_staging` | Build 3 staging models (raw → silver) |
| `dbt_test_staging` | Run tests trên staging (kiểm tra chất lượng silver) |
| `dbt_run_marts` | Build 3 marts models (silver → gold) |
| `dbt_test_marts` | Run tests trên marts |
| `ge_validate` | Run 7 quality checks (RAW + STG + MARTS layers) |
| `log_success` | Log vào bảng `metadata.pipeline_runs` |

## Self-check Phần 5

- [ ] Login Airflow thành công
- [ ] Hiểu DAG là gì
- [ ] Trigger DAG manual
- [ ] Theo dõi 7 tasks xanh lần lượt
- [ ] Đọc được log 1 task

→ Sang Phần 6 — Marquez (lineage).

---

<a id="phần-6"></a>
# PHẦN 6: VERIFY LINEAGE TRONG MARQUEZ

⏱️ **Thời gian**: 5 phút

🎯 **Mục tiêu**: Mở Marquez UI, hiểu lineage là gì, xem 8 jobs đã chạy.

## 6.1 Marquez là gì? (1 câu)

**Marquez** = Server + UI lưu trữ và hiển thị **lineage** (dòng chảy của data và jobs). Khi Airflow chạy DAG, mỗi task tự động gửi event tới Marquez nhờ **OpenLineage** plugin.

💡 **Analogy**: Marquez giống Google Maps cho data — biết được data đi từ đâu đến đâu.

## 6.2 Mở Marquez UI

📝 **Browser**: http://localhost:3000

👀 **Bạn sẽ thấy** (UI không cần login):
```
┌─────────────────────────────────────────────────────────────┐
│  🪲 Marquez                                                 │
├─────────────────────────────────────────────────────────────┤
│  [Search jobs/datasets]                                     │
│                                                             │
│  Namespace: [default ▼]                                     │
│                                                             │
│  Tabs: [Datasets] [Jobs]                                    │
└─────────────────────────────────────────────────────────────┘
```

## 6.3 Chọn namespace `shopvn-airflow`

📝 **Click dropdown "Namespace"** → chọn **`shopvn-airflow`**.

💡 **Namespace** = nhóm jobs/datasets cùng nguồn. Project có:
- `default` — namespace mặc định
- `shopvn-airflow` — events từ Airflow của ShopVN

## 6.4 Xem 8 Jobs đã chạy

📝 **Click tab "Jobs"**.

👀 **Bạn sẽ thấy 8 jobs**:
```
JOB NAME                                  LAST RUN
etl_daily_orders                          ✅ COMPLETED
etl_daily_orders.dbt_run_marts            ✅ COMPLETED
etl_daily_orders.dbt_run_staging          ✅ COMPLETED
etl_daily_orders.dbt_test_marts           ✅ COMPLETED
etl_daily_orders.dbt_test_staging         ✅ COMPLETED
etl_daily_orders.generate_data            ✅ COMPLETED
etl_daily_orders.ge_validate              ✅ COMPLETED
etl_daily_orders.log_success              ✅ COMPLETED
```

✅ **Verify**: 8 jobs, tất cả `COMPLETED`.

💡 **Cách hoạt động**:
- 1 DAG-level job: `etl_daily_orders` (toàn bộ DAG)
- 7 task-level jobs: `etl_daily_orders.<task_name>` (mỗi task riêng)

## 6.5 Click vào 1 job để xem details

📝 **Click `etl_daily_orders.dbt_run_marts`**.

👀 **Bạn sẽ thấy** chi tiết:
```
┌──────────────────────────────────────────────────────────┐
│ Job: etl_daily_orders.dbt_run_marts                       │
├──────────────────────────────────────────────────────────┤
│ Namespace:  shopvn-airflow                                │
│ Type:       BATCH                                         │
│ Latest Run: ✅ COMPLETED (2026-06-14 13:xx)               │
│ Duration:   6.5s                                          │
│                                                           │
│ Facets:                                                   │
│   - documentation: "..."                                  │
│   - sourceCodeLocation: "..."                             │
└──────────────────────────────────────────────────────────┘
```

💡 **Facet** = metadata phụ về job. Vd: documentation, source code link.

## 6.6 Test API trực tiếp

📝 **Lệnh**:
```bash
curl -s "http://localhost:5000/api/v1/namespaces/shopvn-airflow/jobs?limit=20" \
  | python -c "
import sys, json
data = json.load(sys.stdin)
print(f'Total jobs: {len(data[\"jobs\"])}')
for j in data['jobs'][:5]:
    print(f'  - {j[\"name\"]}')
"
```

👀:
```
Total jobs: 8
  - etl_daily_orders
  - etl_daily_orders.dbt_run_marts
  - etl_daily_orders.dbt_run_staging
  - etl_daily_orders.dbt_test_marts
  - etl_daily_orders.dbt_test_staging
```

## 6.7 Lưu ý về Datasets

📝 **Click tab "Datasets"** → bạn sẽ thấy **trống**.

💡 **Tại sao?** OpenLineage default extractors chỉ work cho 1 số operators (PostgresOperator, S3...). Project dùng `BashOperator` cho dbt nên dataset không tự extract. **Chỉ job-level lineage**.

**Nếu muốn dataset lineage thật**: cần tích hợp `dbt-ol` wrapper hoặc dùng SqlOperator. Xem [docs/RUNTIME_NOTES.md #9](docs/RUNTIME_NOTES.md).

## Self-check Phần 6

- [ ] Mở Marquez UI thành công
- [ ] Chọn namespace `shopvn-airflow`
- [ ] Thấy 8 jobs COMPLETED
- [ ] Click vào 1 job xem details

→ Sang Phần 7 — Metrics.

---

<a id="phần-7"></a>
# PHẦN 7: VERIFY METRICS (Prometheus + Grafana)

⏱️ **Thời gian**: 10 phút

🎯 **Mục tiêu**: Mở Prometheus + Grafana, hiểu khái niệm time-series metrics.

## 7.1 Prometheus là gì? (1 câu)

**Prometheus** = time-series database — đo các metrics liên tục theo thời gian. Mỗi 15s nó "**scrape**" (đi lấy) metrics từ các services (PostgreSQL exporter, etc.).

💡 **Analogy**: Như cảm biến nhiệt độ liên tục.

## 7.2 Mở Prometheus UI

📝 **Browser**: http://localhost:9090

👀:
```
┌─────────────────────────────────────────────────────────────┐
│  Prometheus                                                 │
│                                                             │
│  [Expression                                ]  [Execute]    │
│                                                             │
│  Status ▼                                                   │
│    - Targets                                                │
│    - Service Discovery                                      │
│    - Runtime & Build Info                                   │
└─────────────────────────────────────────────────────────────┘
```

## 7.3 Check Status → Targets

📝 **Top menu**: **Status** → **Targets**.

👀 **Bạn sẽ thấy**:
```
postgres (1/1 up)
  ├─ http://postgres-exporter:9187/metrics   UP  Last scrape: 5s ago

prometheus (1/1 up)
  └─ http://localhost:9090/metrics            UP  Last scrape: 8s ago
```

✅ **Verify**: Cả 2 jobs `UP`.

❌ **Nếu postgres `DOWN`**: postgres-exporter container chưa lên. Check `docker ps`.

## 7.4 Query thử

📝 **Vào trang chủ** (click "Prometheus" logo trên cùng).

📝 **Trong ô Expression**, gõ:
```
pg_stat_user_tables_n_live_tup
```

📝 **Click `Execute`** rồi click tab **`Table`**.

👀 **Bạn sẽ thấy** ~10 dòng:
```
pg_stat_user_tables_n_live_tup{datname="warehouse", schemaname="raw", relname="raw_orders"}     15500
pg_stat_user_tables_n_live_tup{datname="warehouse", schemaname="raw", relname="raw_users"}      1000
pg_stat_user_tables_n_live_tup{datname="warehouse", schemaname="marts_marts", relname="fct_orders"}  15000
...
```

💡 **Cách đọc**:
- Tên metric: `pg_stat_user_tables_n_live_tup` (số rows trong bảng)
- `{...}` = **labels** (filter)
- Số cuối = **giá trị** hiện tại

## 7.5 Thử graph

📝 **Click tab `Graph`** → sẽ thấy line chart.

💡 Hiện chỉ là đường thẳng vì chưa có nhiều biến động theo thời gian. Sau khi chạy thêm nhiều DAGs, biểu đồ sẽ có hình.

## 7.6 Grafana — Dashboard đẹp hơn

Prometheus query thô. **Grafana** vẽ dashboard đẹp lên.

📝 **Browser**: http://localhost:3030

👀 **Login page**:
- Username: `admin`
- Password: `admin`

📝 Sau khi login lần đầu, Grafana hỏi **đổi password**. Click **Skip** (cho demo).

## 7.7 Mở dashboard "Data Health Overview"

📝 **Sidebar trái**: click icon 4 ô vuông (Dashboards) → **Browse**.

📝 **Folder "ShopVN"** → click **"ShopVN — Data Health Overview"**.

👀 **Bạn sẽ thấy** dashboard với 5 panels:
```
┌──────────────────┬──────────────────┐
│ Total Tables     │ Total Rows       │
│      10          │   ~40,000        │
└──────────────────┴──────────────────┘
┌─────────────────────────────────────┐
│ PostgreSQL Active Connections       │
│      ── chart over time ──          │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│ Row Count Growth — marts schema     │
│      ── chart over time ──          │
└─────────────────────────────────────┘
┌─────────────────────────────────────┐
│ Tables Last Updated                 │
│      ── table view ──               │
└─────────────────────────────────────┘
```

💡 **Tại sao các chart trông trống?** Mới chạy nên chưa có nhiều data points. Đợi 5-10 phút sẽ có line.

## 7.8 Tự tạo 1 panel đơn giản (optional)

📝 **Click "+ Add" → "Visualization"**.

📝 Trong query editor:
- Data source: **Prometheus**
- Metric: `pg_stat_user_tables_n_live_tup{schemaname="marts_marts"}`

📝 Click **Run query** → xem chart.

💡 Đây là cách tự build panel của riêng bạn.

## Self-check Phần 7

- [ ] Prometheus targets cả 2 UP
- [ ] Query 1 metric ra số
- [ ] Login Grafana admin/admin
- [ ] Mở "Data Health Overview" dashboard
- [ ] Hiểu thế nào là time-series metric

→ Sang Phần 8 — DEMO CHAOS (vui nhất!).

---

<a id="phần-8"></a>
# PHẦN 8: DEMO CHAOS — CHỨNG MINH GIÁ TRỊ PROJECT

⏱️ **Thời gian**: 15 phút

🎯 **Mục tiêu**: Cố tình "phá" data, xem hệ thống bắt lỗi trong < 5 phút (MTTD).

## 8.1 Tại sao demo này quan trọng?

Đây là **moment of truth** của project. Không có observability:
- Sếp mở dashboard sáng mai, thấy số sai → mất niềm tin
- Bạn (DE) mất 4 tiếng debug

Có observability:
- Pipeline tự bắt lỗi
- Alert fire trong < 5 phút
- Recover trước khi sếp phát hiện

## 8.2 Ghi nhận thời điểm hiện tại

📝 **Lệnh** (Git Bash):
```bash
echo "INJECT TIME: $(date +%H:%M:%S)"
```

📝 **PowerShell**:
```powershell
"INJECT TIME: $(Get-Date -Format 'HH:mm:ss')"
```

👀:
```
INJECT TIME: 14:30:45
```

✏️ **Ghi lại con số này** — dùng để tính MTTD ở bước cuối.

## 8.3 INJECT — Phá 30% dữ liệu

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
UPDATE raw.raw_orders
SET amount = NULL
WHERE ctid IN (
    SELECT ctid FROM raw.raw_orders
    ORDER BY RANDOM() LIMIT 5000
);
"
```

**Lệnh này làm gì?**
- Set `amount = NULL` cho 5000 đơn hàng ngẫu nhiên
- Mô phỏng "bug ở source — API tỷ giá trả NULL"

👀:
```
UPDATE 5000
```

## 8.4 Verify chaos đã inject

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -tA -c "
SELECT 'Total: ' || COUNT(*)
       || ' | NULL: ' || COUNT(*) FILTER (WHERE amount IS NULL)
       || ' (' || ROUND(100.0 * COUNT(*) FILTER (WHERE amount IS NULL) / COUNT(*), 1) || '%)'
FROM raw.raw_orders;
"
```

👀:
```
Total: 15500 | NULL: 5000 (32.3%)
```

✅ **Verify**: ~32% rows giờ có amount NULL.

💡 **Trong production**: Đây là silent failure cổ điển. Pipeline vẫn chạy, dashboard vẫn show, nhưng số sai.

## 8.5 Trigger DAG để pipeline gặp data lỗi

📝 **Mở Airflow UI** (http://localhost:8082) → DAG `etl_daily_orders` → click **▶ Trigger DAG**.

📝 **Hoặc qua API**:

Git Bash:
```bash
curl -s -X POST -u admin:admin -H "Content-Type: application/json" \
  -d '{}' http://localhost:8082/api/v1/dags/etl_daily_orders/dagRuns \
  | python -c "import sys, json; print('Triggered:', json.load(sys.stdin)['dag_run_id'])"
```

PowerShell:
```powershell
$creds = [System.Convert]::ToBase64String([System.Text.Encoding]::ASCII.GetBytes("admin:admin"))
$headers = @{ Authorization = "Basic $creds"; "Content-Type" = "application/json" }
$r = Invoke-RestMethod -Method POST -Uri "http://localhost:8082/api/v1/dags/etl_daily_orders/dagRuns" -Headers $headers -Body "{}"
"Triggered: $($r.dag_run_id)"
```

## 8.6 Quan sát DAG fail

📝 **Mở Airflow UI → DAG → tab Graph**.

👀 **Thứ tự bạn sẽ thấy** (~2 phút):
```
generate_data       → 🟢 success
dbt_run_staging     → 🟢 success
dbt_test_staging    → 🟢 success
dbt_run_marts       → 🟢 success
dbt_test_marts      → 🟢 success
ge_validate         → 🔴 FAILED!    ← Đây là điểm bắt được
log_success         → ⚪ Skipped
```

✅ **Verify**: `ge_validate` chuyển 🔴 đỏ.

## 8.7 Đọc error message

📝 **Click vào ô đỏ `ge_validate`** → Click **`Log`**.

📝 **Scroll xuống cuối log**, tìm dòng:
```
RuntimeError: Quality checks FAILED: ['RAW: amount NULL rate < 1%']
```

✅ **Verify**: Error chứa `RAW: amount NULL rate`.

💡 **Cách đọc error**:
- Check name: `RAW: amount NULL rate < 1%`
- Expected: NULL rate < 1%
- Actual: 32.3% (vi phạm)
- → Pipeline FAIL → block downstream

## 8.8 Tính MTTD (Mean Time To Detect)

📝 **Ghi thời điểm detect**:
- Mở log task `ge_validate` → tìm timestamp dòng error
- Ví dụ: `[2026-06-14 14:32:38] RuntimeError: ...`

📝 **Tính**:
```
INJECT:  14:30:45
DETECT:  14:32:38
MTTD = 1 phút 53 giây
```

💡 **Production benchmark**:
- ❌ Không observability: 4-24 GIỜ (CEO complain)
- ✅ Có observability: < 5 phút

→ Project tiết kiệm ~99% thời gian detection.

## 8.9 RECOVER — Phục hồi data

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
UPDATE raw.raw_orders
SET amount = quantity * (10000 + (order_id % 1000) * 1000)::numeric
WHERE amount IS NULL;
"
```

**Lệnh này làm gì?**: Tính lại amount từ quantity (mô phỏng "fix bug ở API tỷ giá").

👀:
```
UPDATE 5000
```

## 8.10 Verify recovery

📝 **Lệnh**:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -tA -c "
SELECT 'NULL: ' || COUNT(*) FILTER (WHERE amount IS NULL) FROM raw.raw_orders;
"
```

👀:
```
NULL: 0
```

✅ **Verify**: 0 NULLs.

## 8.11 Trigger DAG lại — phải success

📝 **Airflow UI → Trigger DAG**.

👀 **Bạn sẽ thấy** (~90s):
```
generate_data       → 🟢
dbt_run_staging     → 🟢
dbt_test_staging    → 🟢
dbt_run_marts       → 🟢
dbt_test_marts      → 🟢
ge_validate         → 🟢 ← Pass lại!
log_success         → 🟢
```

✅ **Verify**: Tất cả 7 tasks xanh.

🎉 **Bạn vừa hoàn thành 1 incident lifecycle hoàn chỉnh**:
```
Inject → Detect (MTTD: 2 phút) → Recover → Verify
```

## 8.12 Mở rộng (Optional)

Có thể thử 5 chaos scenarios khác bằng [scripts/chaos_monkey.py](scripts/chaos_monkey.py):

```bash
# Schema drift
python scripts/chaos_monkey.py --scenario schema_drift --confirm

# Semantic drift (thêm status enum mới)
python scripts/chaos_monkey.py --scenario semantic_drift --confirm

# Duplicate rows
python scripts/chaos_monkey.py --scenario duplicate_rows --severity 0.05 --confirm
```

Xem [docs/DEMO.md](docs/DEMO.md) cho chi tiết.

## Self-check Phần 8

- [ ] Inject chaos (5000 NULLs)
- [ ] Quan sát ge_validate FAIL
- [ ] Đọc được error message
- [ ] Tính MTTD < 5 phút
- [ ] Recovery thành công
- [ ] Trigger lại — pipeline xanh

→ Sang Phần 9 — Khám phá data.

---

<a id="phần-9"></a>
# PHẦN 9: KHÁM PHÁ DỮ LIỆU VỚI SQL

⏱️ **Thời gian**: 10 phút

🎯 **Mục tiêu**: Tự query data trong warehouse, hiểu data thực sự nói gì.

## 9.1 Connect psql trực tiếp (CLI)

📝 **Lệnh**:
```bash
docker exec -it shopvn-postgres psql -U postgres -d warehouse
```

`-it` = interactive terminal (cho phép gõ lệnh trực tiếp).

👀 **Bạn sẽ vào prompt**:
```
warehouse=#
```

📝 **Lệnh hữu ích trong psql**:
- `\dt` — list tables trong schema hiện tại
- `\dt raw.*` — list tables trong schema `raw`
- `\d raw.raw_orders` — xem structure bảng
- `\dn` — list schemas
- `\q` — thoát

## 9.2 Connect DBeaver (UI, recommend)

Nếu đã cài DBeaver (Phần 1.2):

1. **New Database Connection** → PostgreSQL
2. Điền:
   - Host: `localhost`
   - Port: `5432`
   - Database: `warehouse`
   - Username: `postgres`
   - Password: `postgres`
3. **Test Connection** → Finish
4. Browse: warehouse → Schemas → raw / marts_staging / marts_marts

## 9.3 5 query thú vị

### Query 1: Top 10 sản phẩm bán chạy nhất

```sql
SELECT
    p.product_id,
    p.product_name,
    p.category,
    COUNT(*) AS total_orders,
    SUM(o.quantity) AS units_sold,
    SUM(o.amount) AS revenue
FROM marts_marts.fct_orders o
JOIN marts_staging.stg_products p USING (product_id)
WHERE o.is_successful = TRUE
GROUP BY p.product_id, p.product_name, p.category
ORDER BY revenue DESC
LIMIT 10;
```

💡 **Giải thích**:
- `JOIN ... USING (product_id)` = ngắn gọn cho `ON a.product_id = b.product_id`
- `is_successful = TRUE` = filter đơn đã xong (paid/shipped/delivered)
- `LIMIT 10` = chỉ lấy 10 dòng đầu

### Query 2: Doanh thu 7 ngày qua

```sql
SELECT
    order_date,
    SUM(revenue) AS total_revenue,
    SUM(total_orders) AS total_orders,
    SUM(unique_customers) AS unique_customers
FROM marts_marts.mart_revenue_daily
WHERE order_date >= CURRENT_DATE - 7
GROUP BY order_date
ORDER BY order_date DESC;
```

👀 Bạn sẽ thấy doanh thu mỗi ngày trong 7 ngày qua.

### Query 3: VIP analysis — Khách Platinum chi tiêu trung bình

```sql
SELECT
    tier,
    COUNT(*) AS num_customers,
    ROUND(AVG(lifetime_value)) AS avg_ltv,
    ROUND(AVG(total_orders), 1) AS avg_orders_per_customer
FROM marts_marts.dim_users
WHERE lifetime_value > 0
GROUP BY tier
ORDER BY avg_ltv DESC;
```

👀 So sánh bronze/silver/gold/platinum.

### Query 4: Pattern hủy đơn theo payment method

```sql
SELECT
    payment_method,
    COUNT(*) AS total,
    COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'cancelled') / COUNT(*),
        2
    ) AS cancel_rate_pct
FROM marts_staging.stg_orders
GROUP BY payment_method
ORDER BY cancel_rate_pct DESC;
```

💡 Xem method nào có tỷ lệ hủy cao — insight cho Marketing.

### Query 5: New customers tuần qua

```sql
SELECT
    DATE_TRUNC('day', registered_at)::date AS reg_date,
    COUNT(*) AS new_users,
    COUNT(*) FILTER (WHERE tier = 'platinum') AS new_vips
FROM marts_marts.dim_users
WHERE registered_at >= CURRENT_DATE - 7
GROUP BY 1
ORDER BY 1 DESC;
```

## 9.4 Bonus: Lifecycle stage distribution

```sql
SELECT
    lifecycle_stage,
    COUNT(*) AS users,
    ROUND(AVG(lifetime_value)) AS avg_ltv
FROM marts_marts.dim_users
GROUP BY lifecycle_stage
ORDER BY users DESC;
```

👀 Sẽ thấy: active, at_risk, churned, never_purchased.

## Self-check Phần 9

- [ ] Connect được psql hoặc DBeaver
- [ ] Chạy ít nhất 3 queries
- [ ] Đọc được kết quả

→ Sang Phần 10 — cleanup.

---

<a id="phần-10"></a>
# PHẦN 10: DỌN DẸP & RESET

⏱️ **Thời gian**: 3 phút

🎯 **Mục tiêu**: Biết cách dừng services + khi nào reset toàn bộ.

## 10.1 Tạm dừng services (giữ data)

Khi không dùng nữa nhưng muốn giữ data:

📝 **Lệnh**:
```bash
docker compose down
```

**Lệnh này làm gì?**:
- Stop tất cả containers
- Remove containers (nhưng GIỮ volumes = giữ data)
- Lần sau `docker compose up -d` data vẫn còn

👀:
```
[+] Running 11/11
 ✔ Container shopvn-airflow-web    Removed
 ✔ Container shopvn-prometheus     Removed
 ...
 ✔ Network shopvn-network          Removed
```

✅ **Verify**: `docker compose ps` không show containers nào.

## 10.2 Reset toàn bộ (xóa data) ⚠️

Khi muốn bắt đầu sạch lại từ đầu:

📝 **Lệnh**:
```bash
docker compose down -v
```

⚠️ **Cẩn thận**: `-v` = remove **volumes** = xóa hết PostgreSQL data + Grafana settings.

👀:
```
[+] Running 14/14
 ✔ Container ...                Removed
 ✔ Volume project_postgres_data Removed
 ✔ Volume project_grafana_data  Removed
 ✔ Volume project_prometheus_data Removed
```

💡 **Khi nào dùng?**
- Lúc setup ban đầu nếu init script fail (init chỉ chạy 1 lần khi volume mới)
- Reset state để test lại từ đầu
- Free disk space

## 10.3 Khởi động lại

Lần sau khi muốn dùng lại:

📝 **Lệnh**:
```bash
docker compose up -d
```

⏱️ **Lần này nhanh hơn nhiều** (1-2 phút) vì:
- Images đã cached
- Volumes đã có (không cần migration nếu chưa xóa)

⚠️ **Nếu vừa chạy `down -v`**: Cần làm lại từ Phần 3 (seed data).

## 10.4 Khi không muốn shutdown Docker Desktop nhưng tiết kiệm RAM

📝 **Stop riêng 1 service**:
```bash
docker compose stop grafana prometheus alertmanager
```

📝 **Start lại**:
```bash
docker compose start grafana prometheus alertmanager
```

💡 **Khác với restart**: `stop` giữ state, `restart` nhanh hơn.

## Self-check Phần 10

- [ ] Biết khác biệt `down` vs `down -v`
- [ ] Biết khi nào cần reset volume

---

<a id="phần-11"></a>
# PHẦN 11: TROUBLESHOOTING

> Tổ chức theo "Triệu chứng → Chẩn đoán → Fix"

## 11.1 "Port already in use" / "port is already allocated"

**Triệu chứng**:
```
Error response from daemon: ports are not available: ... bind: address already in use.
```

**Chẩn đoán**: Port (vd 8082) đã có process khác đang chiếm.

**Fix 1 — Tìm process chiếm**:
```powershell
# PowerShell
netstat -ano | findstr :8082
# Sẽ in ra PID, kill bằng:
taskkill /PID <PID> /F
```

**Fix 2 — Đổi port** trong `docker-compose.yml`:
```yaml
airflow-webserver:
  ports:
    - "8090:8080"   # đổi 8082 → 8090
```
Rồi `docker compose up -d` lại.

## 11.2 "Airflow login fail" / 401 Unauthorized

**Triệu chứng**: Login admin/admin báo "Invalid login".

**Chẩn đoán**: Container `airflow-init` chưa chạy xong (chưa tạo user admin).

**Fix**:
```bash
docker logs shopvn-airflow-init 2>&1 | tail -5
```

Tìm dòng `User "admin" created with role "Admin"`. Nếu KHÔNG có → init fail.

Re-run init:
```bash
docker compose up -d airflow-init
docker logs shopvn-airflow-init 2>&1 | tail -10
```

Đợi đến khi có "Admin user". Sau đó refresh trang login.

## 11.3 "DAG không xuất hiện trong UI"

**Triệu chứng**: Airflow UI không thấy `etl_daily_orders`.

**Chẩn đoán**:
- Scheduler chưa parse file DAG (đợi 30s)
- DAG file có syntax error

**Fix 1**: Đợi 30 giây, refresh.

**Fix 2** — Check Python syntax:
```bash
docker exec shopvn-airflow-scheduler python /opt/airflow/dags/etl_daily_orders.py
```

Nếu không có output → OK. Nếu có Traceback → đọc error.

**Fix 3** — Check scheduler logs:
```bash
docker logs shopvn-airflow-scheduler 2>&1 | grep -i error | tail -10
```

## 11.4 "Task fail at dbt_run_staging"

**Triệu chứng**: Task `dbt_run_staging` đỏ trong Graph.

**Click task → Log**:

**Lỗi A — `PermissionError: ... /opt/airflow/dbt/logs/dbt.log`**:
- Volume mount Windows permission issue
- **Fix**: Đã có trong DAG (env `DBT_LOG_PATH=/tmp/dbt_logs`). Nếu vẫn lỗi → rebuild Airflow container.

**Lỗi B — `could not translate host name "postgres"`**:
- DNS resolution fail giữa containers
- **Fix**: Restart Docker network:
  ```bash
  docker compose down
  docker compose up -d
  ```

**Lỗi C — `Could not find profile named 'shopvn'`**:
- `DBT_PROFILES_DIR` env không set
- **Fix**: Check `airflow/dags/etl_daily_orders.py` có `dbt_env` dictionary với `DBT_PROFILES_DIR`.

## 11.5 "ge_validate FAIL at first run"

**Triệu chứng**: Run lần đầu (chưa inject chaos) mà `ge_validate` vẫn fail.

**Chẩn đoán**: RAW data chưa có hoặc thiếu.

**Fix**: Verify data:
```bash
docker exec shopvn-postgres psql -U postgres -d warehouse -c "
SELECT COUNT(*) FROM raw.raw_orders;
"
```

Nếu < 1000 → chạy lại seed (Phần 3.2).

## 11.6 "Marquez không có job"

**Triệu chứng**: Marquez UI → Jobs tab trống.

**Chẩn đoán**: OpenLineage chưa fire events.

**Fix**:
1. Verify env trong docker-compose.yml:
   ```yaml
   AIRFLOW__OPENLINEAGE__TRANSPORT: '{"type": "http", "url": "http://marquez:5000", ...}'
   ```
2. Restart Airflow:
   ```bash
   docker compose restart airflow-scheduler airflow-webserver
   ```
3. Trigger DAG mới
4. Check Airflow logs:
   ```bash
   docker logs shopvn-airflow-scheduler 2>&1 | grep -i openlineage | tail -10
   ```

## 11.7 "Grafana dashboard trắng trơn"

**Triệu chứng**: Mở dashboard "Data Health" nhưng không có số.

**Chẩn đoán**:
- Prometheus chưa scrape đủ data
- Datasource lỗi

**Fix 1**: Đợi 30 giây, refresh.

**Fix 2** — Check datasource:
- Grafana → Configuration (icon bánh răng) → Data sources → Prometheus
- Click "Save & test" → phải show "Data source is working".

**Fix 3** — Check Prometheus targets:
- http://localhost:9090/targets
- `postgres-exporter` phải UP.

## 11.8 "Container restart loop"

**Triệu chứng**:
```
shopvn-marquez   Restarting (1) 5 seconds ago
```

**Fix**:
```bash
docker logs shopvn-marquez 2>&1 | tail -30
```

Phổ biến:
- `password authentication failed for user "marquez"` → user chưa tạo trong DB
  - **Fix**: `docker compose down -v && docker compose up -d` (init re-run)

- `Connection refused`: postgres chưa ready
  - **Fix**: Đợi 1 phút, healthcheck sẽ retry.

## 11.9 "docker compose up báo image not found"

**Triệu chứng**:
```
Error: manifest for ... not found
```

**Fix**: Internet bị chặn hoặc image version không tồn tại.

```bash
docker compose pull
```

Xem dòng lỗi cụ thể. Nếu chỉ 1 image lỗi → check version trong docker-compose.yml.

## 11.10 Khi vẫn không fix được

1. Đọc [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md) — 10 issues đã document chi tiết
2. Search GitHub issues:
   - `https://github.com/apache/airflow/issues`
   - `https://github.com/MarquezProject/marquez/issues`
3. Copy error message + Google
4. Hỏi senior / community Vietnam DE

---

<a id="phần-12"></a>
# PHẦN 12: BƯỚC TIẾP THEO

🎉 Bạn đã hoàn thành tutorial! Đây là gợi ý đi tiếp:

## 12.1 Sau khi chạy thành công

**Tuần này**:
- Đọc [HUONG_DAN_HOC_PROJECT.md](HUONG_DAN_HOC_PROJECT.md) — 14k từ giải thích lý thuyết
- Đọc [docs/DEMO.md](docs/DEMO.md) — thử 5 scenarios khác (schema drift, semantic drift...)
- Quay video demo 5 phút đăng LinkedIn

**Tháng này**:
- Customize: thêm bảng `categories`, thêm test mới
- Đọc [docs/RUNTIME_NOTES.md](docs/RUNTIME_NOTES.md) hiểu sâu issues

## 12.2 Customize nhỏ — thử ngay

### Thử 1: Thêm 1 cột vào users

📝 **Sửa** `postgres/init/02-warehouse-schemas.sql`:
```sql
CREATE TABLE IF NOT EXISTS raw.raw_users (
    ...
    referral_code  VARCHAR(20),  -- THÊM
    ...
);
```

📝 **Sửa** `data_generator/faker_shopvn.py`:
```python
users.append((
    user_id,
    fake.email(),
    ...
    fake.lexify('????####'),  -- THÊM referral_code
))
```

📝 **Reset + chạy lại**:
```bash
docker compose down -v
docker compose up -d
# (wait Airflow)
make seed
make dbt-run
```

### Thử 2: Thêm 1 test mới

📝 **Sửa** `dbt/models/staging/schema.yml`:
```yaml
  - name: stg_orders
    columns:
      - name: payment_method
        tests:
          - accepted_values:
              values: ['cod', 'momo', 'zalopay', 'credit_card', 'bank_transfer']
```

📝 **Run test**:
```bash
docker exec shopvn-dbt dbt test --select stg_orders --profiles-dir /usr/app/dbt
```

## 12.3 Học sâu hơn

### Path A: Master existing stack
- **Airflow**: Marc Lamberti YouTube channel (free)
- **dbt**: dbt Learn (https://courses.getdbt.com, free)
- **PostgreSQL**: PostgreSQL Tutorial (postgresqltutorial.com)
- **Docker**: TechWorld with Nana

### Path B: Extend project
- Build custom Airflow image ([RUNTIME_NOTES.md #3](docs/RUNTIME_NOTES.md))
- Setup Great Expectations đầy đủ ([RUNTIME_NOTES.md #6](docs/RUNTIME_NOTES.md))
- Tích hợp `dbt-ol` để có column-level lineage ([RUNTIME_NOTES.md #9](docs/RUNTIME_NOTES.md))
- Thêm streaming với Kafka + Flink

### Path C: Apply cho job
- Add project vào CV với link GitHub
- Quay demo video 5 phút
- Viết blog post (Medium/Dev.to)
- Apply Junior DE / Analytics Engineer roles

## 12.4 Self-check cuối cùng

Sau tutorial này bạn có thể:
- [ ] Tự khởi động stack 10 services bằng 1 lệnh
- [ ] Hiểu vai trò mỗi tool (Airflow, dbt, Marquez, Prometheus, Grafana, GE)
- [ ] Trigger DAG từ UI và đọc logs
- [ ] Khám phá Marquez tìm lineage
- [ ] Build Grafana dashboard
- [ ] Inject chaos + quan sát detection
- [ ] Recovery sau incident
- [ ] Query data warehouse bằng SQL
- [ ] Cleanup an toàn không mất data

→ Nếu check được ≥ 7/9 → **bạn đã sẵn sàng làm Junior Data Engineer**.

---

<a id="appendix-a"></a>
# APPENDIX A: CHEAT SHEET 20 LỆNH HAY DÙNG

## Service Lifecycle

| # | Lệnh | Mục đích |
|---|------|----------|
| 1 | `docker compose up -d` | Start tất cả |
| 2 | `docker compose down` | Stop, giữ data |
| 3 | `docker compose down -v` | Stop + xóa data ⚠️ |
| 4 | `docker compose ps` | List containers |
| 5 | `docker compose logs -f` | Tail logs tất cả |
| 6 | `docker compose restart <service>` | Restart 1 service |
| 7 | `docker compose stop <service>` | Stop 1 service (tiết kiệm RAM) |

## Operations

| # | Lệnh | Mục đích |
|---|------|----------|
| 8 | `make seed` | Seed initial data |
| 9 | `make dbt-run` | Run dbt models |
| 10 | `make dbt-test` | Run dbt tests |
| 11 | `make pipeline` | Trigger Airflow DAG |
| 12 | `make urls` | Print all URLs |

## Debugging

| # | Lệnh | Mục đích |
|---|------|----------|
| 13 | `docker logs <container> 2>&1 \| tail -30` | Tail logs 1 container |
| 14 | `docker exec -it <container> bash` | Shell vào container |
| 15 | `docker exec shopvn-postgres psql -U postgres -d warehouse` | Vào PostgreSQL |
| 16 | `docker inspect <container> --format '{{.State.Status}}'` | Check state |

## SQL Quick

| # | Lệnh trong psql | Mục đích |
|---|-----------------|----------|
| 17 | `\dt schema.*` | List tables |
| 18 | `\d table_name` | Describe table |
| 19 | `\dn` | List schemas |
| 20 | `\q` | Exit |

---

<a id="appendix-b"></a>
# APPENDIX B: SERVICE & PORT MAPPING

| Service | URL | Login | Mục đích |
|---------|-----|-------|----------|
| **Airflow** | http://localhost:8082 | admin / admin | Orchestration UI |
| **Marquez UI** | http://localhost:3000 | - | Lineage graphs |
| **Marquez API** | http://localhost:5000 | - | REST API events |
| **Grafana** | http://localhost:3030 | admin / admin | Dashboards |
| **Prometheus** | http://localhost:9090 | - | Metrics queries |
| **Alertmanager** | http://localhost:9093 | - | Alert routing |
| **PostgreSQL** | localhost:5432 | postgres / postgres | Database |
| **Postgres Exporter** | localhost:9187 | - | PG metrics endpoint |

---

<a id="appendix-c"></a>
# APPENDIX C: KIẾN TRÚC TRONG 100 TỪ

> Cho ai chỉ muốn hiểu nhanh, không đọc HUONG_DAN_HOC.

**ShopVN** mô phỏng data platform cho công ty e-commerce. **Airflow** điều phối pipeline (chạy 2h sáng mỗi ngày). Mỗi đêm: **generate data** giả → **dbt** transform raw → staging → marts (3 layers medallion). **Great Expectations** kiểm tra chất lượng ở mỗi layer. **OpenLineage** + **Marquez** track lineage (data đi từ đâu đến đâu). **Prometheus** scrape metrics mỗi 15s từ PostgreSQL. **Grafana** vẽ dashboard. Nếu rule vi phạm, **Alertmanager** gửi alert tới Slack. Tất cả chạy trong **Docker Compose** — 1 lệnh start. Giá trị: phát hiện silent data failures trong < 5 phút thay vì nhiều giờ.

---

# 🎉 KẾT THÚC TUTORIAL

Cảm ơn bạn đã follow đến cuối! Bạn vừa hoàn thành full lifecycle của 1 data platform thực tế.

## Bước tiếp theo recommend

1. **Hôm nay**: Test 5 chaos scenarios khác từ DEMO.md
2. **Tuần này**: Đọc HUONG_DAN_HOC_PROJECT.md để hiểu lý thuyết sâu
3. **Tháng này**: Quay demo video → đăng LinkedIn → apply Junior DE

## Nếu thấy tutorial này hữu ích

- ⭐ Star project trên GitHub
- 📝 Share với community Vietnam DE
- 🐛 Báo lỗi nếu phát hiện

---

*Tutorial version: 1.0 | Last updated: 2026-06-14*

*Author: Vietnam DE community*


