# =============================================================================
# config.py — Toàn bộ cấu hình tập trung tại một nơi duy nhất.
#
# Nguyên tắc:
#   - Thêm thiết bị mới  → chỉ sửa DEVICES
#   - Thêm thành viên    → chỉ sửa MEMBERS
#   - Thêm service check → chỉ sửa SERVICES
#   - Không sửa bất kỳ file nào khác
# =============================================================================

import os

# ---------------------------------------------------------------------------
# Flask
# ---------------------------------------------------------------------------
APP_HOST  = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT  = int(os.getenv("APP_PORT", "5000"))
DEBUG     = os.getenv("DEBUG", "false").lower() == "true"
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")

# ---------------------------------------------------------------------------
# Database (PostgreSQL)
# ---------------------------------------------------------------------------
DATABASE_URL     = os.getenv("DATABASE_URL", "postgresql://netmon_onesite:netmon_onesite@localhost:5432/netmon_onesite")
DB_POOL_SIZE     = int(os.getenv("DB_POOL_SIZE", "10"))
DB_MAX_OVERFLOW  = int(os.getenv("DB_MAX_OVERFLOW", "20"))
DB_POOL_TIMEOUT  = int(os.getenv("DB_POOL_TIMEOUT", "30"))
DB_ECHO          = os.getenv("DB_ECHO", "false").lower() == "true"

# ---------------------------------------------------------------------------
# Prometheus
# ---------------------------------------------------------------------------
PROMETHEUS_URL   = os.getenv("PROMETHEUS_URL", "http://localhost:9090")
REFRESH_INTERVAL = int(os.getenv("REFRESH_INTERVAL", "15"))
CACHE_TTL        = int(os.getenv("CACHE_TTL", "12"))

# ---------------------------------------------------------------------------
# Thiết bị được giám sát
# ---------------------------------------------------------------------------
DEVICES = [
    {
        "name":        "pfSense",
        "job":         "snmp-pfsense",
        "ip":          "172.24.0.115",
        "type":        "firewall",
        "role":        "firewall",
        "owner":       "tuan",
        "description": "Firewall / NAT / VPN",
    },
    {
        "name":        "Core-Router",
        "job":         "snmp-core-router",
        "ip":          "10.20.0.1",
        "type":        "router",
        "role":        "router",
        "owner":       "vy",
        "description": "Cisco IOSv — OSPF backbone",
    },
    {
        "name":        "SwL3A",
        "job":         "snmp-swl3a",
        "ip":          "10.20.0.2",
        "type":        "switch",
        "role":        "switch",
        "owner":       "trinh",
        "description": "VLAN10 IT · VLAN20 Sales · DHCP",
    },
    {
        "name":        "SwL3B",
        "job":         "snmp-swl3b",
        "ip":          "10.20.0.3",
        "type":        "switch",
        "role":        "switch",
        "owner":       "trinh",
        "description": "VLAN30 HR · VLAN40 Engineering · DHCP",
    },
    {
        "name":        "Server02",
        "job":         "node-server02",
        "ip":          "10.20.200.10",
        "type":        "server",
        "role":        "web",
        "owner":       "vinh",
        "description": "Web Server (Nginx) — DMZ1",
    },
    {
        "name":        "Server01",
        "job":         "node-server01",
        "ip":          "10.20.201.10",
        "type":        "server",
        "role":        "dns-ftp",
        "owner":       "vinh",
        "description": "DNS (BIND9) + FTP (vsftpd) — DMZ2",
    },
]

SERVICES = [
    {
        "name":    "pfSense WebGUI",
        "type":    "https",
        "target":  "https://172.24.0.115",
        "timeout": 5,
        "owner":   "tuan",
    },
    {
        "name":    "Web (Nginx)",
        "type":    "http",
        "target":  "http://10.20.200.10",
        "timeout": 5,
        "owner":   "vinh",
    },
    {
        "name":    "DNS (BIND9)",
        "type":    "dns",
        "target":  "10.20.201.10",
        "query":   "web.lab.local",
        "timeout": 5,
        "owner":   "vinh",
    },
    {
        "name":    "FTP (vsftpd)",
        "type":    "tcp",
        "target":  "10.20.201.10",
        "port":    21,
        "timeout": 5,
        "owner":   "vinh",
    },
]

# ---------------------------------------------------------------------------
# Ngưỡng cảnh báo
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "interface_down":  True,
    "traffic_mbps":    800,
    "error_rate_ps":   10,
    "cpu_percent":     85,
    "memory_percent":  90,
    "disk_percent":    85,
}

# ---------------------------------------------------------------------------
# Alert lifecycle
# ---------------------------------------------------------------------------
PING_FAIL_THRESHOLD       = 3
AUTO_RESOLVE_GRACE        = 300
REMINDER_INTERVAL_SECONDS = 600
REOPEN_GRACE_SECONDS      = 120
MAX_ALERTS                = 5000

# ---------------------------------------------------------------------------
# Thành viên nhóm
# ---------------------------------------------------------------------------
MEMBERS = {
    "vuong": {
        "name":     "Vương",
        "role":     "leader",
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VUONG_ID", "")},
        },
        "notify": ["critical", "warning", "ai-anomaly",
                   "resolved", "daily-summary", "service-down"],
    },
    "vinh": {
        "name":     "Vinh",
        "role":     "member",
        "devices":  ["Server01", "Server02"],
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VINH_ID", "")},
        },
        "notify": ["critical", "warning", "service-down"],
    },
    "trinh": {
        "name":     "Trình",
        "role":     "member",
        "devices":  ["SwL3A", "SwL3B"],
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_TRINH_ID", "")},
        },
        "notify": ["critical", "warning"],
    },
    "vy": {
        "name":     "Vỹ",
        "role":     "member",
        "devices":  ["Core-Router"],
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VY_ID", "")},
        },
        "notify": ["critical", "warning"],
    },
    "tuan": {
        "name":     "Tuấn",
        "role":     "member",
        "devices":  ["pfSense"],
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_TUAN_ID", "")},
        },
        "notify": ["critical", "warning", "service-down"],
    },
}

# ---------------------------------------------------------------------------
# Notification channels
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

EMAIL_ENABLED  = False
EMAIL_SMTP     = os.getenv("EMAIL_SMTP", "smtp.gmail.com")
EMAIL_PORT     = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USER     = os.getenv("EMAIL_USER", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")

# ---------------------------------------------------------------------------
# AI / Groq
# ---------------------------------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL   = "llama-3.3-70b-versatile"
GROQ_ENABLED = bool(GROQ_API_KEY)

MIN_TRAFFIC_BPS = 1_000_000
MIN_CPU_PCT     = 5.0
SCORE_WARNING   = -0.30
SCORE_CRITICAL  = -0.55
MODELS_DIR      = "models"

# ---------------------------------------------------------------------------
# Daily summary time
# ---------------------------------------------------------------------------
DAILY_SUMMARY_HOUR   = int(os.getenv("DAILY_SUMMARY_HOUR", "8"))
DAILY_SUMMARY_MINUTE = int(os.getenv("DAILY_SUMMARY_MINUTE", "0"))
