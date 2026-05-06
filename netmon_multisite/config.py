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
APP_HOST   = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT   = int(os.getenv("APP_PORT", "5000"))
DEBUG      = os.getenv("DEBUG", "false").lower() == "true"
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")

# ---------------------------------------------------------------------------
# Database (PostgreSQL)
# ---------------------------------------------------------------------------
DATABASE_URL    = os.getenv("DATABASE_URL", "postgresql://netmon_multi:netmon_multi@localhost:5432/netmon_multisite")
DB_POOL_SIZE    = int(os.getenv("DB_POOL_SIZE", "10"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))
DB_POOL_TIMEOUT = int(os.getenv("DB_POOL_TIMEOUT", "30"))
DB_ECHO         = os.getenv("DB_ECHO", "false").lower() == "true"

# ---------------------------------------------------------------------------
# Prometheus
# ---------------------------------------------------------------------------
PROMETHEUS_URL   = os.getenv("PROMETHEUS_URL", "http://172.24.0.10:9090")
REFRESH_INTERVAL = int(os.getenv("REFRESH_INTERVAL", "15"))
CACHE_TTL        = int(os.getenv("CACHE_TTL", "12"))

# ---------------------------------------------------------------------------
# Thiết bị được giám sát (nhiều site)
# ---------------------------------------------------------------------------
# type  : "firewall" | "router" | "switch" | "server"
# role  : sub-type dùng cho UI và logic metrics
# site  : tên site — dùng để route alert đến đúng thành viên
DEVICES = [
    # ── Site Vinh (10.0.x.x) ──────────────────────────────────────────
    {"name": "pfSense",     "job": "snmp-pfsense-vinh",      "ip": "172.24.0.110", "type": "firewall", "site": "Vinh", "role": "firewall",  "description": "Firewall / NAT / VPN Gateway"},
    {"name": "Core-Router", "job": "snmp-core-router-vinh",  "ip": "10.0.0.1",     "type": "router",   "site": "Vinh", "role": "router",    "description": "Cisco IOSv — OSPF backbone"},
    {"name": "SwitchL3A",   "job": "snmp-switchl3a-vinh",    "ip": "10.0.0.2",     "type": "switch",   "site": "Vinh", "role": "switch",    "description": "VLAN10 IT · VLAN20 Sales · DHCP"},
    {"name": "SwitchL3B",   "job": "snmp-switchl3b-vinh",    "ip": "10.0.0.3",     "type": "switch",   "site": "Vinh", "role": "switch",    "description": "VLAN30 HR · VLAN40 Engineering"},
    {"name": "Server01",    "job": "node-server01-vinh",     "ip": "10.0.201.10",  "type": "server",   "site": "Vinh", "role": "dns-ftp",   "description": "DNS (BIND9) + FTP (vsftpd)"},
    {"name": "Server02",    "job": "node-server02-vinh",     "ip": "10.0.200.10",  "type": "server",   "site": "Vinh", "role": "web",       "description": "Web Server (Nginx)"},

    # ── Site Vương (10.1.x.x) ─────────────────────────────────────────
    {"name": "pfSense",     "job": "snmp-pfsense-vuong",     "ip": "172.24.0.111", "type": "firewall", "site": "Vuong", "role": "firewall", "description": "Firewall / NAT / VPN Gateway"},
    {"name": "Core-Router", "job": "snmp-core-router-vuong", "ip": "10.1.0.1",     "type": "router",   "site": "Vuong", "role": "router",   "description": "Cisco IOSv — OSPF backbone"},
    {"name": "SwitchL3A",   "job": "snmp-switchl3a-vuong",   "ip": "10.1.0.2",     "type": "switch",   "site": "Vuong", "role": "switch",   "description": "VLAN10 IT · VLAN20 Sales · DHCP"},
    {"name": "SwitchL3B",   "job": "snmp-switchl3b-vuong",   "ip": "10.1.0.3",     "type": "switch",   "site": "Vuong", "role": "switch",   "description": "VLAN30 HR · VLAN40 Engineering"},
    {"name": "Server01",    "job": "node-server01-vuong",    "ip": "10.1.201.10",  "type": "server",   "site": "Vuong", "role": "dns-ftp",  "description": "DNS (BIND9) + FTP (vsftpd)"},
    {"name": "Server02",    "job": "node-server02-vuong",    "ip": "10.1.200.10",  "type": "server",   "site": "Vuong", "role": "web",      "description": "Web Server (Nginx)"},

    # ── Site Vỹ (10.2.x.x) ───────────────────────────────────────────
    {"name": "pfSense",     "job": "snmp-pfsense-vy",        "ip": "172.24.0.112", "type": "firewall", "site": "Vy", "role": "firewall",   "description": "Firewall / NAT / VPN Gateway"},
    {"name": "Core-Router", "job": "snmp-core-router-vy",    "ip": "10.2.0.1",     "type": "router",   "site": "Vy", "role": "router",     "description": "Cisco IOSv — OSPF backbone"},
    {"name": "SwitchL3A",   "job": "snmp-switchl3a-vy",      "ip": "10.2.0.2",     "type": "switch",   "site": "Vy", "role": "switch",     "description": "VLAN10 IT · VLAN20 Sales · DHCP"},
    {"name": "SwitchL3B",   "job": "snmp-switchl3b-vy",      "ip": "10.2.0.3",     "type": "switch",   "site": "Vy", "role": "switch",     "description": "VLAN30 HR · VLAN40 Engineering"},
    {"name": "Server01",    "job": "node-server01-vy",       "ip": "10.2.201.10",  "type": "server",   "site": "Vy", "role": "dns-ftp",    "description": "DNS (BIND9) + FTP (vsftpd)"},
    {"name": "Server02",    "job": "node-server02-vy",       "ip": "10.2.200.10",  "type": "server",   "site": "Vy", "role": "web",        "description": "Web Server (Nginx)"},
]

SERVICES = [
    # Site Vinh
    {"name": "pfSense WebGUI", "site": "Vinh",  "type": "https", "target": "https://172.24.0.110", "timeout": 5},
    {"name": "Web (Nginx)",    "site": "Vinh",  "type": "http",  "target": "http://10.0.200.10",   "timeout": 5},
    {"name": "DNS (BIND9)",    "site": "Vinh",  "type": "dns",   "target": "10.0.201.10", "query": "web.lab.local", "timeout": 5},
    {"name": "FTP (vsftpd)",   "site": "Vinh",  "type": "tcp",   "target": "10.0.201.10", "port": 21, "timeout": 5},
    # Site Vương
    {"name": "pfSense WebGUI", "site": "Vuong", "type": "https", "target": "https://172.24.0.111", "timeout": 5},
    {"name": "Web (Nginx)",    "site": "Vuong", "type": "http",  "target": "http://10.1.200.10",   "timeout": 5},
    {"name": "DNS (BIND9)",    "site": "Vuong", "type": "dns",   "target": "10.1.201.10", "query": "web.lab.local", "timeout": 5},
    {"name": "FTP (vsftpd)",   "site": "Vuong", "type": "tcp",   "target": "10.1.201.10", "port": 21, "timeout": 5},
    # Site Vỹ
    {"name": "pfSense WebGUI", "site": "Vy",    "type": "https", "target": "https://172.24.0.112", "timeout": 5},
    {"name": "Web (Nginx)",    "site": "Vy",    "type": "http",  "target": "http://10.2.200.10",   "timeout": 5},
    {"name": "DNS (BIND9)",    "site": "Vy",    "type": "dns",   "target": "10.2.201.10", "query": "web.lab.local", "timeout": 5},
    {"name": "FTP (vsftpd)",   "site": "Vy",    "type": "tcp",   "target": "10.2.201.10", "port": 21, "timeout": 5},
]

# ---------------------------------------------------------------------------
# Ngưỡng cảnh báo
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "interface_down": True,
    "traffic_mbps":   800,
    "error_rate_ps":  10,
    "cpu_percent":    85,
    "memory_percent": 90,
    "disk_percent":   85,
    "service_down":   True,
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
# role : "leader" nhận tất cả | "member" nhận alert của site mình
# site : None cho leader (nhận tất cả), tên site cho member
MEMBERS = {
    "vuong": {
        "name":     "Vuong",
        "role":     "leader",
        "site":     None,
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VUONG_ID", "")},
        },
        "notify": ["critical", "warning", "ai-anomaly", "resolved", "daily-summary", "service-down"],
    },
    "vinh": {
        "name":     "Vinh",
        "role":     "member",
        "site":     "Vinh",
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VINH_ID", "")},
        },
        "notify": ["critical", "warning", "service-down"],
    },
    "vy": {
        "name":     "Vy",
        "role":     "member",
        "site":     "Vy",
        "channels": {
            "telegram": {"chat_id": os.getenv("TELEGRAM_VY_ID", "")},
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
MIN_MEM_PCT     = 10.0
MIN_DISK_PCT    = 1.0
MIN_ERRORS      = 10_000
SCORE_WARNING   = -0.30
SCORE_CRITICAL  = -0.55
MODELS_DIR      = "models"

# ---------------------------------------------------------------------------
# Daily summary time
# ---------------------------------------------------------------------------
DAILY_SUMMARY_HOUR   = int(os.getenv("DAILY_SUMMARY_HOUR", "8"))
DAILY_SUMMARY_MINUTE = int(os.getenv("DAILY_SUMMARY_MINUTE", "0"))

# ---------------------------------------------------------------------------
# Thành viên (cho landing page)
# ---------------------------------------------------------------------------
TEAM_MEMBERS = [
    {"name": "Vuong",  "role": "Leader",              "ip": "172.24.0.10",  "site": "Site 2", "avatar": "🔥"},
    {"name": "Vinh",   "role": "PNETLab Engineer",    "ip": "172.24.0.200", "site": "Site 1", "avatar": "🖥"},
    {"name": "Tuan",   "role": "Security Analyst",    "ip": "172.24.0.20",  "site": "—",      "avatar": "🛡"},
    {"name": "Trinh",  "role": "Monitoring Engineer", "ip": "172.24.0.40",  "site": "—",      "avatar": "📊"},
    {"name": "Vy",     "role": "Network Engineer",    "ip": "172.24.0.150", "site": "Site 3", "avatar": "🌐"},
]
