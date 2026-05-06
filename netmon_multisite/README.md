# NetMon Multisite

Hệ thống giám sát mạng tập trung cho **nhiều site** (chi nhánh), xây dựng bằng Flask + Prometheus + PostgreSQL.  
Mỗi site có thiết bị và thành viên phụ trách riêng; alert được route đúng đến người quản lý của từng site.

---

## Mục lục

1. [Tổng quan kiến trúc](#1-tổng-quan-kiến-trúc)
2. [Cấu trúc thư mục](#2-cấu-trúc-thư-mục)
3. [Yêu cầu hệ thống](#3-yêu-cầu-hệ-thống)
4. [Cài đặt & khởi động](#4-cài-đặt--khởi-động)
5. [Cấu hình](#5-cấu-hình)
6. [Database PostgreSQL](#6-database-postgresql)
7. [Luồng hoạt động](#7-luồng-hoạt-động)
8. [API Reference](#8-api-reference)
9. [Thêm Site / Thiết bị / Thành viên](#9-thêm-site--thiết-bị--thành-viên)
10. [Thông báo Telegram](#10-thông-báo-telegram)
11. [AI / Groq](#11-ai--groq)
12. [Troubleshooting](#12-troubleshooting)

---

## 1. Tổng quan kiến trúc

```
┌─────────────────────────────────────────────────────────┐
│                    NetMon Multisite                      │
│                                                         │
│  Flask App (app.py)                                     │
│  ├── Background Workers                                 │
│  │   ├── _metrics_worker   → Prometheus + Alert check  │
│  │   ├── _checker_worker   → Service endpoint check    │
│  │   └── _daily_worker     → Daily summary (8:00 AM)   │
│  │                                                      │
│  ├── Routes                                             │
│  │   ├── /                 → Landing page              │
│  │   ├── /dashboard        → Dashboard UI             │
│  │   ├── /alerts           → Alerts UI                │
│  │   └── /ai               → AI Agent UI              │
│  │                                                      │
│  └── Services                                           │
│      ├── prometheus.py     → Query Prometheus metrics  │
│      ├── alerting.py       → Alert lifecycle + DB save │
│      ├── checker.py        → HTTP/DNS/TCP/Ping checks  │
│      ├── notifications.py  → Telegram routing          │
│      ├── ai_service.py     → Groq LLM integration      │
│      └── timezone.py       → VN timezone helpers       │
│                                                         │
│  Database (PostgreSQL)                                  │
│  ├── alerts                → Alert history             │
│  └── service_checks        → Service check history     │
└─────────────────────────────────────────────────────────┘

Prometheus ←── SNMP Exporter ←── pfSense / Router / Switch
           ←── Node Exporter  ←── Linux Server
```

**Đặc điểm nổi bật so với netmon_onesite:**
- Hỗ trợ **nhiều site** (Vinh, Vuong, Vy,...) — mỗi site có thiết bị và member riêng
- Alert và service check đều lưu **trường `site`** trong DB
- Notification router gửi đúng **member phụ trách site** đó
- Dashboard có thể filter theo site

---

## 2. Cấu trúc thư mục

```
netmon_multisite/
├── app.py                      # Entry point, background workers
├── config.py                   # Toàn bộ cấu hình (DEVICES, SERVICES, MEMBERS...)
├── requirements.txt
├── .env.example                # Mẫu biến môi trường
├── .gitignore
│
├── database/
│   ├── __init__.py             # Engine, session factory, init_db()
│   ├── models.py               # SQLAlchemy models: Alert, ServiceCheck
│   └── repository.py           # Tất cả DB queries (AlertRepository, ServiceCheckRepository)
│
├── services/
│   ├── timezone.py             # Helper giờ Việt Nam (UTC+7)
│   ├── prometheus.py           # Lấy metrics từ Prometheus API
│   ├── data_collector.py       # Thu thập dữ liệu thiết bị
│   ├── alerting.py             # Alert lifecycle, debounce, auto-resolve
│   ├── checker.py              # HTTP/HTTPS/DNS/TCP/Ping endpoint checks
│   ├── notifications.py        # Telegram channel + routing theo site
│   └── ai_service.py           # Groq LLM — phân tích, chat, anomaly
│
├── routes/
│   ├── __init__.py
│   ├── dashboard.py            # /dashboard, /api/devices, /api/summary, /api/chart
│   ├── alerts.py               # /alerts, /api/alerts, /api/alerts/<id>/resolve
│   └── ai_agent.py             # /ai, /api/ai/chat
│
├── templates/
│   ├── base.html
│   ├── index.html              # Landing page (danh sách site + team)
│   ├── dashboard.html          # Dashboard chính
│   ├── alerts.html             # Trang quản lý alerts
│   └── ai_agent.html           # AI Agent chat
│
├── static/
│   └── style.css
│
├── models/                     # Isolation Forest .pkl files
├── data/                       # Thư mục dữ liệu runtime
└── scripts/
    └── setup_db.sh             # Script cài PostgreSQL + tạo DB tự động
```

---

## 3. Yêu cầu hệ thống

| Thành phần | Phiên bản |
|---|---|
| Python | 3.10+ |
| PostgreSQL | 13+ |
| Prometheus | 2.x |
| SNMP Exporter | bất kỳ |
| Node Exporter | bất kỳ (cho server metrics) |

**Python packages** (xem `requirements.txt`):
```
flask, requests, sqlalchemy, psycopg2-binary,
groq, scikit-learn, joblib, numpy, dnspython
```

---

## 4. Cài đặt & khởi động

### Bước 1 — Clone và cài dependencies

```bash
cd netmon_multisite
pip install -r requirements.txt
```

### Bước 2 — Cài PostgreSQL và tạo database

```bash
sudo bash scripts/setup_db.sh
```

Script này tự động:
- Cài `postgresql`, `libpq-dev`
- Tạo user `netmon_multi` và database `netmon_multisite`
- Tối ưu cấu hình PostgreSQL cho monitoring workload
- Tạo file `.env` từ `.env.example`

> Để đổi password DB: `NETMON_DB_PASSWORD=mypassword sudo bash scripts/setup_db.sh`

### Bước 3 — Cấu hình `.env`

```bash
# Sau khi setup_db.sh chạy xong, file .env đã được tạo
nano .env
```

Các biến **bắt buộc** phải điền:
```env
TELEGRAM_BOT_TOKEN=<token từ @BotFather>
TELEGRAM_VUONG_ID=<chat_id của Vuong>
TELEGRAM_VINH_ID=<chat_id của Vinh>
TELEGRAM_VY_ID=<chat_id của Vy>
GROQ_API_KEY=<key từ console.groq.com>
PROMETHEUS_URL=http://<ip-prometheus>:9090
```

### Bước 4 — Chạy ứng dụng

```bash
python app.py
```

Truy cập: `http://0.0.0.0:5000`

### Chạy với systemd (production)

```ini
# /etc/systemd/system/netmon-multisite.service
[Unit]
Description=NetMon Multisite
After=network.target postgresql.service

[Service]
User=www-data
WorkingDirectory=/opt/netmon_multisite
ExecStart=/usr/bin/python3 /opt/netmon_multisite/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable netmon-multisite
sudo systemctl start  netmon-multisite
sudo journalctl -u netmon-multisite -f
```

---

## 5. Cấu hình

Toàn bộ cấu hình nằm trong **`config.py`** — không cần sửa file nào khác.

### Thêm thiết bị

```python
# config.py → DEVICES
DEVICES = [
    {
        "name":        "pfSense",          # Tên hiển thị trên dashboard
        "job":         "snmp-pfsense-vinh",# Prometheus job label
        "ip":          "172.24.0.110",     # IP dùng để ping check
        "type":        "firewall",         # firewall | router | switch | server
        "site":        "Vinh",             # ← tên site (khớp với MEMBERS[x]["site"])
        "role":        "firewall",         # sub-type cho UI/metrics logic
        "description": "Firewall / NAT",
    },
]
```

### Thêm service check

```python
# config.py → SERVICES
SERVICES = [
    {"name": "Web (Nginx)", "site": "Vinh", "type": "http",
     "target": "http://10.0.200.10", "timeout": 5},
    # type: http | https | dns | tcp | ping
    # dns thêm trường: "query": "web.lab.local"
    # tcp thêm trường: "port": 21
]
```

### Ngưỡng cảnh báo

```python
# config.py → THRESHOLDS
THRESHOLDS = {
    "interface_down": True,   # Cảnh báo khi interface adminUp nhưng operDown
    "traffic_mbps":   800,    # Cảnh báo khi traffic > 800 Mbps
    "error_rate_ps":  10,     # Cảnh báo khi lỗi > 10/s
    "cpu_percent":    85,
    "memory_percent": 90,
    "disk_percent":   85,
}
```

### Alert lifecycle timings

```python
PING_FAIL_THRESHOLD       = 3    # Fail 3 lần liên tiếp mới raise alert
AUTO_RESOLVE_GRACE        = 300  # Chờ 5 phút trước khi auto-resolve
REMINDER_INTERVAL_SECONDS = 600  # Nhắc lại mỗi 10 phút nếu chưa xử lý
REOPEN_GRACE_SECONDS      = 120  # Chờ 2 phút sau resolve trước khi tạo alert mới
```

---

## 6. Database PostgreSQL

### Schema

**Bảng `alerts`**

| Cột | Kiểu | Mô tả |
|---|---|---|
| `id` | VARCHAR(36) | UUID primary key |
| `created_at` | TIMESTAMP | Thời điểm tạo (giờ VN) |
| `site` | VARCHAR(64) | Tên site (Vinh / Vuong / Vy) |
| `device` | VARCHAR(64) | Tên thiết bị |
| `severity` | VARCHAR(16) | `critical` / `warning` / `info` |
| `category` | VARCHAR(32) | `offline` / `interface` / `traffic` / `server` / `ai-anomaly` |
| `message` | TEXT | Nội dung cảnh báo |
| `details` | TEXT | Chi tiết bổ sung |
| `sub_key` | VARCHAR(128) | Key dedup (site::device::category::sub) |
| `resolved` | BOOLEAN | Đã xử lý chưa |
| `resolved_by` | VARCHAR(64) | Người xử lý |
| `resolved_at` | TIMESTAMP | Thời điểm xử lý |
| `resolved_note` | TEXT | Ghi chú khi xử lý |
| `resolve_mode` | VARCHAR(16) | `human` / `auto` |

**Bảng `service_checks`**

| Cột | Kiểu | Mô tả |
|---|---|---|
| `id` | BIGINT | Auto-increment PK |
| `checked_at` | TIMESTAMP | Thời điểm kiểm tra |
| `site` | VARCHAR(64) | Tên site |
| `name` | VARCHAR(64) | Tên service |
| `check_type` | VARCHAR(16) | `http` / `https` / `dns` / `tcp` / `ping` |
| `target` | VARCHAR(256) | URL / IP đích |
| `status` | VARCHAR(8) | `up` / `down` |
| `latency_ms` | FLOAT | Độ trễ (ms) |
| `error` | VARCHAR(256) | Thông báo lỗi |
| `status_code` | SMALLINT | HTTP status code |

### Kết nối trực tiếp

```bash
psql -U netmon_multi -d netmon_multisite -h localhost

# Xem alerts gần đây
SELECT site, device, severity, message, created_at
FROM alerts
ORDER BY created_at DESC
LIMIT 20;

# Thống kê theo site
SELECT site, severity, COUNT(*) as cnt
FROM alerts
WHERE resolved = false
GROUP BY site, severity
ORDER BY site, severity;

# Service uptime 24h
SELECT site, name, status, checked_at
FROM service_checks
WHERE checked_at > NOW() - INTERVAL '24 hours'
ORDER BY checked_at DESC;
```

---

## 7. Luồng hoạt động

### Alert lifecycle

```
Prometheus metrics
       │
       ▼
prometheus.py: get_all_device_data()
       │  (mỗi REFRESH_INTERVAL giây)
       ▼
alerting.py: check_and_fire(data)
       │
       ├─ Tăng fail_count cho mỗi anomaly
       │
       ├─ fail_count >= threshold? ──YES──► Lưu vào DB (alert_repo.save)
       │                                   Gửi Telegram (notifier.send_alert)
       │                                     ├── Leader (tất cả sites)
       │                                     └── Site member (đúng site)
       │
       ├─ Anomaly cleared? ──► grace_deadline = now + 300s
       │                       Sau 300s: auto-resolve + notify leader
       │
       └─ Vẫn active > 10 phút? ──► send_reminder → site member
```

### Notification routing (multisite)

```
Alert từ Site "Vinh"
       │
       ▼
NotificationRouter.send_alert()
       ├── Leader (Vuong): nhận TẤT CẢ alerts mọi site
       └── Site member (Vinh): nhận alerts của site Vinh
```

---

## 8. API Reference

### Dashboard

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/dashboard` | Trang dashboard HTML |
| GET | `/api/devices` | Tất cả thiết bị + metrics hiện tại |
| GET | `/api/summary` | Tóm tắt số lượng up/down/warning |
| GET | `/api/services` | Kết quả service check mới nhất |
| GET | `/api/chart/<job>` | Dữ liệu chart lịch sử (`?minutes=60&type=router`) |

### Alerts

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/alerts` | Trang alerts HTML |
| GET | `/api/alerts` | Danh sách alerts (có filter) |
| GET | `/api/alerts/stats` | Thống kê tổng hợp |
| GET | `/api/alerts/history` | Timeline alert theo bucket |
| POST | `/api/alerts/<id>/resolve` | Xử lý alert |
| POST | `/api/alerts/clear` | Xóa tất cả alerts |

**Query params cho `/api/alerts`:**
```
severity=critical|warning|info
category=offline|interface|traffic|server|ai-anomaly
status=resolved|unresolved
device=pfSense
site=Vinh
from=2025-04-01T00:00:00
to=2025-04-30T23:59:59
limit=300
```

**Body cho `/api/alerts/<id>/resolve`:**
```json
{
  "resolved_by": "Vinh",
  "note": "Đã khởi động lại interface"
}
```

### AI Agent

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/ai` | Trang AI Agent HTML |
| POST | `/api/ai/chat` | Chat với AI về hạ tầng mạng |

---

## 9. Thêm Site / Thiết bị / Thành viên

### Thêm site mới (ví dụ Site "Hung")

**Bước 1** — Thêm thiết bị trong `DEVICES`:
```python
{"name": "pfSense", "job": "snmp-pfsense-hung", "ip": "172.24.0.113",
 "type": "firewall", "site": "Hung", "role": "firewall", "description": "..."},
```

**Bước 2** — Thêm services trong `SERVICES`:
```python
{"name": "pfSense WebGUI", "site": "Hung", "type": "https",
 "target": "https://172.24.0.113", "timeout": 5},
```

**Bước 3** — Thêm member trong `MEMBERS`:
```python
"hung": {
    "name":     "Hung",
    "role":     "member",
    "site":     "Hung",           # ← khớp với site trong DEVICES
    "channels": {
        "telegram": {"chat_id": os.getenv("TELEGRAM_HUNG_ID", "")},
    },
    "notify": ["critical", "warning", "service-down"],
},
```

**Bước 4** — Thêm vào `.env`:
```env
TELEGRAM_HUNG_ID=<chat_id của Hung>
```

**Không cần sửa bất kỳ file nào khác.**

---

## 10. Thông báo Telegram

### Lấy chat_id

1. Tìm bot của bạn trên Telegram và `/start`
2. Truy cập: `https://api.telegram.org/bot<TOKEN>/getUpdates`
3. Tìm trường `"chat": {"id": ...}` trong response

### Các loại thông báo

| Loại | Ai nhận | Khi nào |
|---|---|---|
| `critical` | Leader + Site member | CPU/RAM/Disk quá ngưỡng, device offline |
| `warning` | Leader + Site member | Traffic cao, lỗi interface |
| `service-down` | Leader + Site member | HTTP/DNS/TCP check thất bại |
| `resolved` | Leader | Alert được xử lý (human hoặc auto) |
| `ai-anomaly` | Leader | Isolation Forest phát hiện bất thường |
| `daily-summary` | Leader | Báo cáo tổng kết 8:00 sáng hàng ngày |

### Thêm kênh thông báo mới (ví dụ Slack)

```python
# services/notifications.py
class SlackChannel(NotificationChannel):
    channel_name = "slack"

    def send(self, recipient_config: dict, message: str) -> bool:
        webhook = recipient_config.get("webhook_url", "")
        requests.post(webhook, json={"text": message})
        return True
```

Thêm vào `_CHANNEL_REGISTRY` và cập nhật `channels` của member trong `config.py`.

---

## 11. AI / Groq

Tính năng AI sử dụng model `llama-3.3-70b-versatile` qua Groq API.

**Lấy API key miễn phí:** https://console.groq.com

**Các tính năng:**
- Chat về tình trạng hạ tầng mạng
- Phân tích nguyên nhân alert
- Đề xuất hành động xử lý
- Isolation Forest phát hiện anomaly trên metrics server

**Isolation Forest models** (trong `models/`):
- `isolation_forest_cpu_percent.pkl`
- `isolation_forest_mem_used_pct.pkl`
- `isolation_forest_disk_used_pct.pkl`
- `isolation_forest_traffic_in_bps.pkl`
- `isolation_forest_traffic_out_bps.pkl`
- `isolation_forest_in_errors.pkl`
- `isolation_forest_out_errors.pkl`

---

## 12. Troubleshooting

### App không start — lỗi DB

```
sqlalchemy.exc.OperationalError: could not connect to server
```
→ Kiểm tra PostgreSQL đang chạy:
```bash
sudo systemctl status postgresql
# Kiểm tra DATABASE_URL trong .env
psql -U netmon_multi -d netmon_multisite -h localhost
```

### Không nhận được Telegram

→ Kiểm tra:
```bash
# Test token
curl https://api.telegram.org/bot<TOKEN>/getMe

# Test gửi tin
curl -X POST https://api.telegram.org/bot<TOKEN>/sendMessage \
  -d "chat_id=<CHAT_ID>&text=test"
```
→ Đảm bảo `TELEGRAM_BOT_TOKEN` và `TELEGRAM_*_ID` đúng trong `.env`

### Không thấy metrics

→ Kiểm tra Prometheus job labels khớp với `DEVICES[x]["job"]` trong `config.py`:
```bash
curl http://<prometheus>:9090/api/v1/targets
```

### Alert không tự resolve

→ `AUTO_RESOLVE_GRACE = 300` — chờ 5 phút sau khi fault cleared  
→ Resolve thủ công qua giao diện `/alerts`

### Xem logs

```bash
# Nếu chạy trực tiếp
python app.py 2>&1 | tee netmon.log

# Nếu chạy systemd
sudo journalctl -u netmon-multisite -f --since "1 hour ago"
```
