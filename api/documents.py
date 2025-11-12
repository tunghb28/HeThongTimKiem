from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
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
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in ['.pdf', '.docx', '.doc']:
            raise HTTPException(status_code=400, detail="Chỉ chấp nhận file PDF và Word (.docx, .doc)")
        
        # Tạo thư mục uploads nếu chưa có
        upload_dir = "uploads"
        os.makedirs(upload_dir, exist_ok=True)
        
        # Lưu file
        file_path = os.path.join(upload_dir, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Lấy thông tin file
        file_size = os.path.getsize(file_path)
        
        # Xử lý OCR/Text extraction
        ocr_result = ocr_service.extract_text_from_file(file_path)
        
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


@router.post("/upload-image")
async def upload_image(
    file: UploadFile = File(...),
    title: str = Form(...),
    document_type: str = Form("quyết định"),
    year: int = Form(...),
    month: Optional[int] = Form(None),
    department: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Upload một ảnh (chụp tài liệu) và xử lý OCR tương tự file PDF.
    """
    try:
        # Kiểm tra file type ảnh
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in ['.jpg', '.jpeg', '.png', '.tiff', '.tif']:
            raise HTTPException(status_code=400, detail="Chỉ chấp nhận file ảnh (.jpg, .jpeg, .png, .tiff)")

        # Tạo thư mục uploads nếu chưa có
        upload_dir = "uploads"
        os.makedirs(upload_dir, exist_ok=True)

        # Lưu file
        file_path = os.path.join(upload_dir, f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}")
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Lấy thông tin file
        file_size = os.path.getsize(file_path)

        # OCR cho ảnh
        ocr_result = ocr_service.extract_text_from_image(file_path)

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
            print(f"Warning: Không thể thêm document {document.id} vào vector database")

        return {
            "message": "Upload ảnh thành công",
            "document_id": document.id,
            "title": title,
            "file_size": file_size,
            "page_count": ocr_result['page_count'],
            "text_length": len(ocr_result['text']),
            "vector_added": vector_success
        }

    except Exception as e:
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
        
        # Xóa DocumentMetadata trước
        if document.document_metadata:
            db.delete(document.document_metadata)
        
        # Xóa khỏi database
        db.delete(document)
        db.commit()
        
        return {"message": "Xóa tài liệu thành công"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/system/ocr-status")
async def get_ocr_status():
    """
    Kiểm tra trạng thái OCR system
    """
    try:
        # Kiểm tra Poppler nếu chưa được kiểm tra
        if ocr_service.poppler_available is None:
            ocr_service.poppler_available = ocr_service._check_poppler_availability()
        
        return {
            "poppler_available": ocr_service.poppler_available,
            "tesseract_path": "tesseract",
            "status": "Poppler có sẵn" if ocr_service.poppler_available else "Poppler không có sẵn - sử dụng phương pháp thay thế",
            "recommendation": "Hệ thống hoạt động bình thường" if ocr_service.poppler_available else "Để có OCR chính xác, vui lòng cài đặt Poppler"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}/test-ocr")
async def test_document_ocr(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Test chất lượng OCR của tài liệu
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=404, detail="File không tồn tại")
        
        # Test OCR quality
        ocr_result = ocr_service.test_ocr_quality(document.file_path)
        
        return {
            "document_id": document_id,
            "title": document.title,
            "file_path": document.file_path,
            "ocr_test": ocr_result
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{document_id}/reprocess")
async def reprocess_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Xử lý lại tài liệu với OCR mới
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=404, detail="File không tồn tại")
        
        # Xử lý lại OCR
        if document.file_path.lower().endswith('.pdf'):
            result = ocr_service.extract_text_from_pdf(document.file_path)
        elif document.file_path.lower().endswith(('.docx', '.doc')):
            result = ocr_service.extract_text_from_word(document.file_path)
        else:
            raise HTTPException(status_code=400, detail="Định dạng file không được hỗ trợ")
        
        if not result['success']:
            raise HTTPException(status_code=500, detail=f"Lỗi xử lý: {result['error']}")
        
        # Cập nhật nội dung trong database
        document.content = result['text']
        document.page_count = result['page_count']
        
        # Cập nhật metadata
        metadata = ocr_service.extract_metadata_from_text(result['text'])
        if document.document_metadata:
            document.document_metadata.year = metadata.get('year', document.document_metadata.year)
            document.document_metadata.month = metadata.get('month', document.document_metadata.month)
            document.document_metadata.document_type = metadata.get('document_type', document.document_metadata.document_type)
            document.document_metadata.department = metadata.get('department', document.document_metadata.department)
        
        db.commit()
        
        # Cập nhật vector database
        vector_service.delete_document(document_id)
        vector_service.add_document(
            document_id=document_id,
            title=document.title,
            content=result['text'],
            metadata={
                'year': document.document_metadata.year if document.document_metadata else None,
                'month': document.document_metadata.month if document.document_metadata else None,
                'document_type': document.document_metadata.document_type if document.document_metadata else None,
                'department': document.document_metadata.department if document.document_metadata else None
            }
        )
        
        return {
            "message": "Xử lý lại tài liệu thành công",
            "document_id": document_id,
            "text_length": len(result['text']),
            "page_count": result['page_count']
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}/export-word")
async def export_document_word(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Xuất tài liệu sang file Word với format giống PDF gốc
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not os.path.exists(document.file_path):
            raise HTTPException(status_code=404, detail="File không tồn tại")
        
        # Tạo tên file Word
        safe_title = "".join(c for c in document.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        word_filename = f"{document_id}_{safe_title}.docx"
        word_path = os.path.join("exports", word_filename)
        
        # Tạo thư mục exports nếu chưa có
        os.makedirs("exports", exist_ok=True)
        
        # Xuất sang Word
        if document.file_path.lower().endswith('.pdf'):
            # Ưu tiên: nhúng ảnh trang để giữ nguyên layout
            success = ocr_service.export_to_word_as_images(document.file_path, word_path)

            if not success:
                # Thử cách 2: tái tạo theo text + formatting span
                success = ocr_service.export_to_word_with_format(document.file_path, word_path)

            if not success:
                # Cách 3: Fallback - xuất text đơn giản
                logger.warning("Không thể xuất theo layout hoặc theo format, fallback sang xuất text đơn giản")
                result = ocr_service.extract_text_from_pdf(document.file_path)
                if result['success']:
                    success = ocr_service.export_to_word_simple(
                        result['text'], 
                        word_path, 
                        document.title
                    )
        else:
            # Với file Word, copy trực tiếp
            import shutil
            shutil.copy2(document.file_path, word_path)
            success = True
        
        if not success:
            raise HTTPException(status_code=500, detail="Không thể xuất file Word")
        
        # Trả về file
        return FileResponse(
            path=word_path,
            filename=word_filename,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{document_id}/export-text")
async def export_document_text(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    Xuất nội dung text của tài liệu ra file .txt
    """
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not document.ocr_text:
            raise HTTPException(status_code=404, detail="Tài liệu không có nội dung text")
        
        # Tạo thư mục exports nếu chưa có
        export_dir = "exports"
        os.makedirs(export_dir, exist_ok=True)
        
        # Tạo tên file export
        safe_title = "".join(c for c in document.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        export_filename = f"{document_id}_{safe_title}.txt"
        export_path = os.path.join(export_dir, export_filename)
        
        # Xuất text
        success = ocr_service.export_text_to_file(document.ocr_text, export_path)
        
        if not success:
            raise HTTPException(status_code=500, detail="Lỗi khi xuất file text")
        
        from fastapi.responses import FileResponse
        return FileResponse(
            path=export_path,
            filename=export_filename,
            media_type='text/plain'
        )
        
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
