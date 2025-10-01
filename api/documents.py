from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
import os
import shutil
from datetime import datetime

from models.database import get_db
from models.document import Document, DocumentMetadata
from services.ocr_service import OCRService
from services.vector_service import VectorService
from services.search_service import SearchService

router = APIRouter(prefix="/api/documents", tags=["documents"])

# Khởi tạo services
ocr_service = OCRService()
vector_service = VectorService()
search_service = SearchService(vector_service)

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(...),
    document_type: str = Form("quyết định"),
    year: int = Form(...),
    month: Optional[int] = Form(None),
    department: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Upload và xử lý tài liệu PDF
    """
    try:
        # Kiểm tra file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Chỉ chấp nhận file PDF")
        
        # Tạo thư mục uploads nếu chưa có
        upload_dir = "uploads"
        os.makedirs(upload_dir, exist_ok=True)
        
        # Lưu file
        file_path = os.path.join(upload_dir, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Lấy thông tin file
        file_size = os.path.getsize(file_path)
        
        # Xử lý OCR
        ocr_result = ocr_service.extract_text_from_pdf(file_path)
        
        if not ocr_result['success']:
            # Xóa file nếu OCR thất bại
            os.remove(file_path)
            raise HTTPException(status_code=500, detail=f"Lỗi OCR: {ocr_result['error']}")
        
        # Tạo document trong database
        document = Document(
            title=title,
            document_type=document_type,
            year=year,
            month=month,
            file_path=file_path,
            ocr_text=ocr_result['text'],
            file_size=file_size,
            page_count=ocr_result['page_count']
        )
        
        db.add(document)
        db.commit()
        db.refresh(document)
        
        # Trích xuất metadata từ text
        metadata = ocr_service.extract_metadata_from_text(ocr_result['text'])
        
        # Tạo document metadata
        doc_metadata = DocumentMetadata(
            document_id=document.id,
            category=metadata.get('category'),
            keywords=metadata.get('keywords', []),
            department=department or metadata.get('department'),
            status="hiệu lực"
        )
        
        db.add(doc_metadata)
        db.commit()
        
        # Thêm vào vector database
        vector_metadata = {
            'title': title,
            'year': year,
            'document_type': document_type,
            'department': department or metadata.get('department')
        }
        
        vector_success = vector_service.add_document(
            document.id, 
            ocr_result['text'], 
            vector_metadata
        )
        
        if not vector_success:
            # Log warning nhưng không fail request
            print(f"Warning: Không thể thêm document {document.id} vào vector database")
        
        return {
            "message": "Upload thành công",
            "document_id": document.id,
            "title": title,
            "file_size": file_size,
            "page_count": ocr_result['page_count'],
            "text_length": len(ocr_result['text']),
            "vector_added": vector_success
        }
        
    except Exception as e:
        # Xóa file nếu có lỗi
        if 'file_path' in locals() and os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/")
async def get_documents(
    skip: int = 0,
    limit: int = 20,
    year: Optional[int] = None,
    document_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Lấy danh sách tài liệu
    """
    try:
        query = db.query(Document)
        
        if year:
            query = query.filter(Document.year == year)
        if document_type:
            query = query.filter(Document.document_type == document_type)
        
        documents = query.offset(skip).limit(limit).all()
        
        results = []
        for doc in documents:
            result = {
                'id': doc.id,
                'title': doc.title,
                'document_type': doc.document_type,
                'year': doc.year,
                'month': doc.month,
                'file_size': doc.file_size,
                'page_count': doc.page_count,
                'created_at': doc.created_at,
                'department': doc.document_metadata.department if doc.document_metadata else None
            }
            results.append(result)
        
        return {
            "documents": results,
            "total": len(results)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}")
async def get_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Lấy thông tin chi tiết của một tài liệu
    """
    try:
        document = search_service.get_document_by_id(db, document_id)
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        return document
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}/content")
async def get_document_content(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Lấy nội dung text của tài liệu
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        return {
            "id": document.id,
            "title": document.title,
            "content": document.ocr_text or "Không có nội dung",
            "file_path": document.file_path,
            "file_size": document.file_size,
            "page_count": document.page_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}/download")
async def download_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Tải file PDF gốc
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=404, detail="File không tồn tại")
        
        from fastapi.responses import FileResponse
        return FileResponse(
            path=document.file_path,
            filename=os.path.basename(document.file_path),
            media_type='application/pdf'
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{document_id}")
async def delete_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Xóa tài liệu
    """
    try:
        # Lấy document
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        # Xóa file
        if os.path.exists(document.file_path):
            os.remove(document.file_path)
        
        # Xóa khỏi vector database
        vector_service.delete_document(document_id)
        
        # Xóa khỏi database
        db.delete(document)
        db.commit()
        
        return {"message": "Xóa tài liệu thành công"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats/overview")
async def get_stats(db: Session = Depends(get_db)):
    """
    Lấy thống kê tổng quan
    """
    try:
        # Thống kê database
        total_docs = db.query(Document).count()
        
        # Tính tổng dung lượng
        total_size_result = db.query(func.sum(Document.file_size)).scalar()
        total_size = total_size_result if total_size_result else 0
        
        # Thống kê theo năm
        year_stats = db.query(Document.year, func.count(Document.id)).group_by(Document.year).all()
        
        # Thống kê theo loại
        type_stats = db.query(Document.document_type, func.count(Document.id)).group_by(Document.document_type).all()
        
        # Thống kê vector database
        try:
            vector_stats = vector_service.get_collection_stats()
            vector_chunks = vector_stats.get('total_chunks', 0)
        except:
            vector_chunks = 0
        
        return {
            "total_documents": total_docs,
            "total_size_mb": round(total_size / (1024 * 1024), 2) if total_size > 0 else 0,
            "year_distribution": [{"year": year, "count": count} for year, count in year_stats],
            "type_distribution": [{"type": doc_type, "count": count} for doc_type, count in type_stats],
            "vector_chunks": vector_chunks
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
