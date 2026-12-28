from sqlalchemy import JSON, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from ..database.database import Base, now, uid


class Job(Base):
    __tablename__ = "jobs"
    analysis_id = Column(String, primary_key=True, default=uid)
    package_id = Column(ForeignKey("packages.package_id"), index=True, nullable=False)
    package = relationship("Package", back_populates="jobs")
    report = relationship("Report", uselist=False, cascade="all, delete-orphan")
    status = Column(String, index=True, default="QUEUED")
    progress = Column(Integer, default=0)
    created_at = Column(String, index=True, default=now)
    started_at = Column(String)
    completed_at = Column(String)
    error = Column(String)
    integration_modes = Column(JSON, nullable=False)
