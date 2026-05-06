# database/repository.py
# Tất cả DB query tập trung. Dùng now_vn_naive() cho mọi thời gian.

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import desc, func

from database import get_db
from database.models import Alert, ServiceCheck
from services.timezone import now_vn_naive, cutoff_vn


class AlertRepository:

    def save(self, data: dict) -> str:
        if not data.get("id"):
            data["id"] = str(uuid.uuid4())
        if isinstance(data.get("created_at"), str):
            try:
                data["created_at"] = datetime.fromisoformat(data["created_at"])
            except ValueError:
                data["created_at"] = now_vn_naive()
        elif "created_at" not in data:
            data["created_at"] = now_vn_naive()

        with get_db() as db:
            db.add(Alert(**data))
        return data["id"]

    def resolve(self, alert_id: str, resolved_by: str, note: str = "", mode: str = "human") -> bool:
        with get_db() as db:
            row = db.query(Alert).filter(Alert.id == alert_id).first()
            if not row:
                return False
            row.resolved      = True
            row.resolved_by   = resolved_by
            row.resolved_at   = now_vn_naive()
            row.resolved_note = note
            row.resolve_mode  = mode
        return True

    def resolve_by_subkey(self, sub_key: str, mode: str = "auto") -> list[dict]:
        resolved = []
        with get_db() as db:
            rows = (
                db.query(Alert)
                .filter(Alert.sub_key == sub_key, Alert.resolved == False)
                .all()
            )
            now = now_vn_naive()
            for row in rows:
                row.resolved      = True
                row.resolved_at   = now
                row.resolve_mode  = mode
                row.resolved_by   = "system"
                row.resolved_note = "Condition cleared automatically"
                resolved.append(row.to_dict())
        return resolved

    def delete_all(self) -> int:
        with get_db() as db:
            return db.query(Alert).delete()

    def get_many(
        self,
        limit:    int = 300,
        severity: Optional[str] = None,
        category: Optional[str] = None,
        resolved: Optional[bool] = None,
        device:   Optional[str] = None,
        site:     Optional[str] = None,
        from_dt:  Optional[datetime] = None,
        to_dt:    Optional[datetime] = None,
    ) -> list[dict]:
        with get_db() as db:
            q = db.query(Alert).order_by(desc(Alert.created_at))
            if severity is not None: q = q.filter(Alert.severity == severity)
            if category is not None: q = q.filter(Alert.category == category)
            if device   is not None: q = q.filter(Alert.device   == device)
            if site     is not None: q = q.filter(Alert.site     == site)
            if resolved is not None: q = q.filter(Alert.resolved == resolved)
            if from_dt  is not None: q = q.filter(Alert.created_at >= from_dt)
            if to_dt    is not None: q = q.filter(Alert.created_at <= to_dt)
            return [row.to_dict() for row in q.limit(limit)]

    def get_by_id(self, alert_id: str) -> Optional[dict]:
        with get_db() as db:
            row = db.query(Alert).filter(Alert.id == alert_id).first()
            return row.to_dict() if row else None

    def get_active_by_subkey(self, sub_key: str) -> Optional[dict]:
        with get_db() as db:
            row = (
                db.query(Alert)
                .filter(Alert.sub_key == sub_key, Alert.resolved == False)
                .order_by(desc(Alert.created_at))
                .first()
            )
            return row.to_dict() if row else None

    def get_stats(self) -> dict:
        with get_db() as db:
            total      = db.query(func.count(Alert.id)).scalar() or 0
            critical   = db.query(func.count(Alert.id)).filter(Alert.severity == "critical").scalar() or 0
            warning    = db.query(func.count(Alert.id)).filter(Alert.severity == "warning").scalar()  or 0
            ai_count   = db.query(func.count(Alert.id)).filter(Alert.category == "ai-anomaly").scalar() or 0
            unresolved = db.query(func.count(Alert.id)).filter(Alert.resolved == False).scalar() or 0
        return {"total": total, "critical": critical, "warning": warning,
                "ai": ai_count, "unresolved": unresolved}

    def get_timeline(self, from_dt: datetime, to_dt: datetime, bucket: str = "day") -> list[dict]:
        trunc_map = {"hour": "hour", "day": "day", "week": "week", "month": "month"}
        trunc = trunc_map.get(bucket, "day")
        with get_db() as db:
            rows = (
                db.query(
                    func.date_trunc(trunc, Alert.created_at).label("bucket"),
                    Alert.severity,
                    func.count(Alert.id).label("cnt"),
                )
                .filter(Alert.created_at.between(from_dt, to_dt))
                .group_by("bucket", Alert.severity)
                .order_by("bucket")
                .all()
            )
        buckets: dict = {}
        for row in rows:
            label = str(row.bucket)[:16]
            if label not in buckets:
                buckets[label] = {"label": label, "critical": 0, "warning": 0, "total": 0}
            buckets[label][row.severity] = buckets[label].get(row.severity, 0) + row.cnt
            buckets[label]["total"] += row.cnt
        return list(buckets.values())


class ServiceCheckRepository:

    def save(self, result: dict) -> None:
        with get_db() as db:
            db.add(ServiceCheck(
                site        = result.get("site", ""),
                name        = result["name"],
                check_type  = result.get("type", ""),
                target      = result.get("target", ""),
                status      = result.get("status", "unknown"),
                latency_ms  = result.get("latency_ms"),
                error       = result.get("error", ""),
                status_code = result.get("status_code"),
            ))

    def get_latest(self) -> list[dict]:
        """Lấy kết quả mới nhất cho mỗi (site, name)."""
        with get_db() as db:
            rows = (
                db.query(ServiceCheck)
                .distinct(ServiceCheck.site, ServiceCheck.name)
                .order_by(ServiceCheck.site, ServiceCheck.name, desc(ServiceCheck.checked_at))
                .all()
            )
            return [r.to_dict() for r in rows]

    def get_uptime_pct(self, name: str, site: str = "", hours: int = 24) -> float:
        cutoff = cutoff_vn(hours)
        with get_db() as db:
            q = db.query(func.count(ServiceCheck.id)).filter(
                ServiceCheck.name == name, ServiceCheck.checked_at >= cutoff
            )
            if site:
                q = q.filter(ServiceCheck.site == site)
            total = q.scalar() or 0

            q2 = db.query(func.count(ServiceCheck.id)).filter(
                ServiceCheck.name == name,
                ServiceCheck.checked_at >= cutoff,
                ServiceCheck.status == "up",
            )
            if site:
                q2 = q2.filter(ServiceCheck.site == site)
            up = q2.scalar() or 0
        return round(up / total * 100, 2) if total else 0.0


alert_repo   = AlertRepository()
service_repo = ServiceCheckRepository()
