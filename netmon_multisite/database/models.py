# database/models.py
from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime,
    Float, Index, SmallInteger, String, Text,
)
from sqlalchemy.orm import DeclarativeBase
from services.timezone import now_vn_naive


class Base(DeclarativeBase):
    pass


class Alert(Base):
    __tablename__ = "alerts"

    id            = Column(String(36),  primary_key=True)
    created_at    = Column(DateTime,    nullable=False, default=now_vn_naive)
    site          = Column(String(64),  nullable=False, default="")
    device        = Column(String(64),  nullable=False)
    severity      = Column(String(16),  nullable=False)
    category      = Column(String(32),  nullable=False)
    message       = Column(Text,        nullable=False)
    details       = Column(Text,        default="")
    sub_key       = Column(String(128), default="")
    resolved      = Column(Boolean,     nullable=False, default=False)
    resolved_by   = Column(String(64))
    resolved_at   = Column(DateTime)
    resolved_note = Column(Text)
    resolve_mode  = Column(String(16))

    __table_args__ = (
        Index("ix_alert_created",         "created_at"),
        Index("ix_alert_site",            "site"),
        Index("ix_alert_device",          "device"),
        Index("ix_alert_severity",        "severity"),
        Index("ix_alert_resolved",        "resolved"),
        Index("ix_alert_site_resolved",   "site", "resolved"),
        Index("ix_alert_device_resolved", "device", "resolved"),
        Index("ix_alert_sev_created",     "severity", "created_at"),
        Index("ix_alert_subkey",          "sub_key"),
    )

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "timestamp":     self.created_at.isoformat() if self.created_at else "",
            "site":          self.site or "",
            "device":        self.device,
            "severity":      self.severity,
            "category":      self.category,
            "message":       self.message,
            "details":       self.details or "",
            "sub_key":       self.sub_key or "",
            "resolved":      self.resolved,
            "resolved_by":   self.resolved_by,
            "resolved_at":   self.resolved_at.isoformat() if self.resolved_at else None,
            "resolved_note": self.resolved_note,
            "resolve_mode":  self.resolve_mode,
        }


class ServiceCheck(Base):
    __tablename__ = "service_checks"

    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    checked_at  = Column(DateTime,  nullable=False, default=now_vn_naive)
    site        = Column(String(64), nullable=False, default="")
    name        = Column(String(64), nullable=False)
    check_type  = Column(String(16))
    target      = Column(String(256))
    status      = Column(String(8),  nullable=False)
    latency_ms  = Column(Float)
    error       = Column(String(256))
    status_code = Column(SmallInteger)

    __table_args__ = (
        Index("ix_svc_site_name_time", "site", "name", "checked_at"),
        Index("ix_svc_status",         "status"),
    )

    def to_dict(self) -> dict:
        return {
            "checked_at":  self.checked_at.isoformat() if self.checked_at else "",
            "site":        self.site or "",
            "name":        self.name,
            "type":        self.check_type,
            "target":      self.target,
            "status":      self.status,
            "latency_ms":  self.latency_ms,
            "error":       self.error,
            "status_code": self.status_code,
        }
