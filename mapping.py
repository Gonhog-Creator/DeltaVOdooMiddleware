from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import Config

Base = declarative_base()


class ExternalMapping(Base):
    __tablename__ = "external_mapping"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String(50), nullable=False)
    external_ref = Column(String(255), nullable=False)
    odoo_id = Column(Integer, nullable=False)
    odoo_model = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (UniqueConstraint("entity_type", "external_ref", name="uq_entity_external_ref"),)


engine = create_engine(Config.MAPPING_DB_URL)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    Base.metadata.create_all(engine)


def get_mapping(entity_type: str, external_ref: str):
    session = SessionLocal()
    try:
        return (
            session.query(ExternalMapping)
            .filter_by(entity_type=entity_type, external_ref=external_ref)
            .first()
        )
    finally:
        session.close()


def get_all_mappings(limit=200):
    session = SessionLocal()
    try:
        return (
            session.query(ExternalMapping)
            .order_by(ExternalMapping.id.desc())
            .limit(limit)
            .all()
        )
    finally:
        session.close()


def upsert_mapping(entity_type: str, external_ref: str, odoo_id: int, odoo_model: str):
    session = SessionLocal()
    try:
        mapping = (
            session.query(ExternalMapping)
            .filter_by(entity_type=entity_type, external_ref=external_ref)
            .first()
        )
        if mapping:
            mapping.odoo_id = odoo_id
            mapping.updated_at = datetime.now(timezone.utc)
        else:
            mapping = ExternalMapping(
                entity_type=entity_type,
                external_ref=external_ref,
                odoo_id=odoo_id,
                odoo_model=odoo_model,
            )
            session.add(mapping)
        session.commit()
        session.refresh(mapping)
        return mapping
    finally:
        session.close()
