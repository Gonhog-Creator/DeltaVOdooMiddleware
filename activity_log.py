from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from mapping import Base, SessionLocal


class ActivityLog(Base):
    __tablename__ = "activity_log"

    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    direction = Column(String(10), nullable=False)
    entity_type = Column(String(50))
    external_ref = Column(String(255))
    method = Column(String(10))
    path = Column(String(255))
    status_code = Column(Integer)
    summary = Column(Text)


def log_activity(
    direction, entity_type=None, external_ref=None, method=None, path=None, status_code=None, summary=None
):
    session = SessionLocal()
    try:
        entry = ActivityLog(
            direction=direction,
            entity_type=entity_type,
            external_ref=external_ref,
            method=method,
            path=path,
            status_code=status_code,
            summary=summary,
        )
        session.add(entry)
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()


def get_recent_activity(limit=100):
    session = SessionLocal()
    try:
        return session.query(ActivityLog).order_by(ActivityLog.id.desc()).limit(limit).all()
    finally:
        session.close()
