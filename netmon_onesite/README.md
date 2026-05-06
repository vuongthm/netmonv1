# NetMon — Onesite

Hệ thống giám sát hạ tầng mạng nội bộ theo thời gian thực.

## Tính năng

- **Dashboard** — trạng thái thiết bị, traffic, interface, CPU/RAM/Disk
- **Alerts** — cảnh báo có ngưỡng, auto-resolve, lifecycle đầy đủ
- **AI Agent** — Isolation Forest anomaly detection + chat Groq LLM
- **Telegram** — thông báo tức thì đến đúng người phụ trách

## Thành viên & phân công

| Thành viên | Vai trò  | Thiết bị phụ trách          |
|------------|----------|-----------------------------|
| Vương      | Leader   | Nhận tất cả thông báo       |
| Vinh       | Member   | Server01, Server02          |
| Trình      | Member   | SwL3A, SwL3B                |
| Vỹ         | Member   | Core-Router                 |
| Tuấn       | Member   | pfSense                     |

## Thiết bị giám sát

| Thiết bị    | IP             | Loại     | Phụ trách |
|-------------|----------------|----------|-----------|
| pfSense     | 172.24.0.115   | Firewall | Tuấn      |
| Core-Router | 10.20.0.1      | Router   | Vỹ        |
| SwL3A       | 10.20.0.2      | Switch   | Trình     |
| SwL3B       | 10.20.0.3      | Switch   | Trình     |
| Server02    | 10.20.200.10   | Server   | Vinh      |
| Server01    | 10.20.201.10   | Server   | Vinh      |

## Cài đặt nhanh

```bash
cp .env.example .env
# Điền TELEGRAM_BOT_TOKEN và các TELEGRAM_*_ID vào .env
bash scripts/setup_db.sh
pip install -r requirements.txt
python app.py
```

## Cấu trúc dự án

```
netmon_onesite/
├── config.py              # Toàn bộ cấu hình (devices, members, thresholds)
├── app.py                 # Entry point + background workers
├── routes/
│   ├── dashboard.py       # API dashboard
│   ├── alerts.py          # API alerts
│   └── ai_agent.py        # API AI
├── services/
│   ├── collector.py       # Thu thập Prometheus metrics
│   ├── alerting.py        # Logic alert lifecycle
│   ├── checker.py         # Kiểm tra services (HTTP/DNS/TCP)
│   ├── notifications.py   # Gửi Telegram/Email/Slack
│   ├── ai_service.py      # Isolation Forest + Groq LLM
│   └── timezone.py        # Timezone Việt Nam
├── database/
│   ├── models.py          # SQLAlchemy models
│   ├── repository.py      # DB queries
│   └── __init__.py        # DB init
└── templates/
    ├── index.html          # Landing page
    ├── dashboard.html      # Dashboard chính
    ├── alerts.html         # Trang alerts
    └── ai_agent.html       # Trang AI
```

## Cấu hình thêm thiết bị / thành viên

Chỉ cần sửa `config.py`:
- **Thêm thiết bị** → thêm entry vào `DEVICES`
- **Thêm thành viên** → thêm entry vào `MEMBERS`, thêm `TELEGRAM_*_ID` vào `.env`
- **Thêm service check** → thêm entry vào `SERVICES`

Không cần sửa bất kỳ file nào khác.
