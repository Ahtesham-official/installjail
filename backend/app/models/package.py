from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from ..database.database import Base, now, uid


class Package(Base):
    __tablename__ = "packages"
    package_id = Column(String, primary_key=True, default=uid)
    original_filename = Column(String, nullable=False)
    storage = Column(String, nullable=False, unique=True)
    file_size = Column(Integer, nullable=False)
    sha256 = Column(String, unique=True, nullable=False)
    package_type = Column(String, nullable=False)
    uploaded_at = Column(String, index=True, default=now)
    jobs = relationship("Job", back_populates="package", cascade="all, delete-orphan")
