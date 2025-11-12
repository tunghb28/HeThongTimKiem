from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from .database import Base

class Document(Base):
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    document_type = Column(String(100), nullable=False)  # quyết định, thông báo, quy chế
    year = Column(Integer, nullable=False)
    month = Column(Integer)
    file_path = Column(String(500), nullable=False)
    ocr_text = Column(Text)
    file_size = Column(Integer)  # bytes
    page_count = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationship
    document_metadata = relationship("DocumentMetadata", back_populates="document", uselist=False)

class DocumentMetadata(Base):
    __tablename__ = "document_metadata"
    
    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    category = Column(String(100))  # học tập, nghiên cứu, hành chính
    keywords = Column(ARRAY(String))  # PostgreSQL array
    department = Column(String(200))
    status = Column(String(50), default="hiệu lực")  # hiệu lực, hết hiệu lực
    summary = Column(Text)  # Tóm tắt nội dung
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationship
    document = relationship("Document", back_populates="document_metadata")
