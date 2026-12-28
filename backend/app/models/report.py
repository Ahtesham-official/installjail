from sqlalchemy import JSON, Column, ForeignKey, String

from ..database.database import Base, now, uid


class Report(Base):
    __tablename__ = "reports"
    report_id = Column(String, primary_key=True)
    analysis_id = Column(ForeignKey("jobs.analysis_id"), unique=True, nullable=False)
    package_id = Column(ForeignKey("packages.package_id"), index=True, nullable=False)
    risk_engine_results = Column(JSON)
    sandbox_results = Column(JSON)
    overall_assessment = Column(String)
    report_json = Column(JSON, nullable=False)
    created_at = Column(String, index=True, default=now)


class Telemetry(Base):
    __tablename__ = "telemetry"
    id = Column(String, primary_key=True, default=uid)
    kind = Column(String)
    payload = Column(JSON)
    created_at = Column(String, default=now)
