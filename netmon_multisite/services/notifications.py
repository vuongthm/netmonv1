# services/notifications.py
# =============================================================================
# Hệ thống thông báo có thể mở rộng.
#
# Kiến trúc:
#   NotificationChannel (abstract)
#       ├── TelegramChannel
#       ├── EmailChannel      (placeholder)
#       └── SlackChannel      (placeholder)
#
#   NotificationRouter
#       - Nhận alert/event
#       - Tìm thành viên liên quan (theo site)
#       - Gửi qua đúng channel của từng người
# =============================================================================

import threading
from abc import ABC, abstractmethod
from typing import Optional

import requests

import config


# =============================================================================
# Abstract base
# =============================================================================

class NotificationChannel(ABC):

    @abstractmethod
    def send(self, recipient_config: dict, message: str) -> bool:
        pass

    @property
    @abstractmethod
    def channel_name(self) -> str:
        pass


# =============================================================================
# Telegram Channel
# =============================================================================

class TelegramChannel(NotificationChannel):

    channel_name = "telegram"

    def send(self, recipient_config: dict, message: str) -> bool:
        token   = config.TELEGRAM_BOT_TOKEN
        chat_id = recipient_config.get("chat_id", "")

        if not token or not chat_id or "CHAT_ID" in chat_id:
            return False

        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
                timeout=10,
            )
            return resp.status_code == 200
        except Exception:
            return False


# =============================================================================
# Email Channel (placeholder)
# =============================================================================

class EmailChannel(NotificationChannel):

    channel_name = "email"

    def send(self, recipient_config: dict, message: str) -> bool:
        if not config.EMAIL_ENABLED:
            return False
        print(f"[email] not implemented yet — would send to {recipient_config.get('address')}")
        return False


# =============================================================================
# Slack Channel (placeholder)
# =============================================================================

class SlackChannel(NotificationChannel):

    channel_name = "slack"

    def send(self, recipient_config: dict, message: str) -> bool:
        print("[slack] not implemented yet")
        return False


# =============================================================================
# Registry
# =============================================================================

_CHANNEL_REGISTRY: dict[str, NotificationChannel] = {
    ch.channel_name: ch()
    for ch in [TelegramChannel, EmailChannel, SlackChannel]
}


# =============================================================================
# Message builders
# =============================================================================

_SEV_EMOJI = {"critical": "🔴", "warning": "🟡", "info": "🔵"}
_SEV_LABEL = {"critical": "CRITICAL", "warning": "WARNING", "info": "INFO"}


def _fmt_alert(alert: dict, for_leader: bool = False, site_member_name: str = "") -> str:
    sev    = alert.get("severity", "info")
    emoji  = _SEV_EMOJI.get(sev, "⚪")
    label  = _SEV_LABEL.get(sev, sev.upper())
    ts     = alert.get("timestamp", "")[:19].replace("T", " ")
    site   = alert.get("site", "")
    device = alert.get("device", "")
    msg    = alert.get("message", "")

    lines = [
        f"{emoji} <b>[{label}] {site} / {device}</b>",
        msg,
        f"🕐 {ts}",
    ]
    if for_leader and site_member_name:
        lines.append(f"👤 Site member: {site_member_name}")
    return "\n".join(lines)


def _fmt_reminder(alert: dict) -> str:
    sev   = alert.get("severity", "info")
    emoji = _SEV_EMOJI.get(sev, "⚪")
    site  = alert.get("site", "")
    return (
        f"⏰ <b>[REMINDER] {site} / {alert.get('device')}</b>\n"
        f"{alert.get('message')}\n"
        f"<i>Vấn đề chưa được xử lý. Vui lòng kiểm tra.</i>"
    )


def _fmt_resolved(alert: dict, resolved_by: str, note: str = "") -> str:
    from services.timezone import now_vn_naive
    ts    = now_vn_naive().strftime("%Y-%m-%d %H:%M:%S")
    site  = alert.get("site", "")
    lines = [
        f"✅ <b>[RESOLVED] {site} / {alert.get('device')}</b>",
        alert.get("message", ""),
        f"👤 Resolved by: <b>{resolved_by}</b>",
    ]
    if note:
        lines.append(f"📝 {note}")
    lines.append(f"🕐 {ts}")
    return "\n".join(lines)


def _fmt_daily(summary: dict) -> str:
    from services.timezone import now_vn_naive
    ts = now_vn_naive().strftime("%d/%m/%Y %H:%M")
    return (
        f"📊 <b>[DAILY REPORT] NetMon Multisite</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🖥️  Devices: {summary.get('up', 0)}/{summary.get('total', 0)} online\n"
        f"🔴 Critical alerts: {summary.get('critical_count', 0)}\n"
        f"🟡 Warning alerts:  {summary.get('warning_count', 0)}\n"
        f"🔌 Services down: {summary.get('svc_down', 0)}\n"
        f"🕐 {ts}"
    )


# =============================================================================
# NotificationRouter — gửi đúng người, đúng channel
# =============================================================================

class NotificationRouter:

    def _get_leader(self) -> Optional[dict]:
        for m in config.MEMBERS.values():
            if m["role"] == "leader":
                return m
        return None

    def _get_site_member(self, site: str) -> Optional[dict]:
        """Tìm member phụ trách site."""
        for m in config.MEMBERS.values():
            if m.get("role") == "member" and m.get("site") == site:
                return m
        return None

    def _is_subscribed(self, member: dict, category: str, severity: str) -> bool:
        notify = member.get("notify", [])
        return category in notify or severity in notify

    def _send_async(self, member: dict, message: str) -> None:
        def _worker():
            for ch_name, ch_cfg in member.get("channels", {}).items():
                channel = _CHANNEL_REGISTRY.get(ch_name)
                if channel:
                    channel.send(ch_cfg, message)

        threading.Thread(target=_worker, daemon=True).start()

    # ------------------------------------------------------------------

    def send_alert(self, alert: dict, notify_leader: bool = True) -> None:
        site     = alert.get("site", "")
        category = alert.get("category", "")
        severity = alert.get("severity", "info")

        site_member      = self._get_site_member(site)
        site_member_name = site_member["name"] if site_member else "—"

        # Gửi leader
        if notify_leader:
            leader = self._get_leader()
            if leader and self._is_subscribed(leader, category, severity):
                self._send_async(leader, _fmt_alert(alert, for_leader=True,
                                                     site_member_name=site_member_name))

        # Gửi site member (nếu khác leader)
        if site_member and site_member.get("role") != "leader":
            if self._is_subscribed(site_member, category, severity):
                self._send_async(site_member, _fmt_alert(alert))

    def send_reminder(self, alert: dict) -> None:
        site        = alert.get("site", "")
        site_member = self._get_site_member(site)
        if site_member and self._is_subscribed(site_member, alert.get("category", ""), alert.get("severity", "")):
            self._send_async(site_member, _fmt_reminder(alert))

    def send_resolved(self, alert: dict, resolved_by: str, note: str = "") -> None:
        leader = self._get_leader()
        if leader and "resolved" in leader.get("notify", []):
            self._send_async(leader, _fmt_resolved(alert, resolved_by, note))

    def send_daily_summary(self, summary: dict) -> None:
        leader = self._get_leader()
        if leader and "daily-summary" in leader.get("notify", []):
            self._send_async(leader, _fmt_daily(summary))


notifier = NotificationRouter()
