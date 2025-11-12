from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Dict, Any
from pydantic import BaseModel

from models.database import get_db
from models.document import Document, DocumentMetadata
from services.vector_service import VectorService
from services.search_service import SearchService

router = APIRouter(prefix="/api/search", tags=["search"])

# Khởi tạo services
vector_service = VectorService()
search_service = SearchService(vector_service)

class SearchRequest(BaseModel):
    query: str
    search_type: str = "both"  # "keyword", "semantic", "both"
    filters: Optional[Dict[str, Any]] = None
    limit: int = 20

class SearchResponse(BaseModel):
    keyword_results: List[Dict]
    semantic_results: List[Dict]
    combined_results: List[Dict]
    total_found: int
    query: str
    search_type: str

@router.post("/", response_model=SearchResponse)
async def search_documents(
    request: SearchRequest,
    db: Session = Depends(get_db)
):
    """
    Tìm kiếm tài liệu với nhiều phương thức
    """
    try:
        if not request.query.strip():
            raise HTTPException(status_code=400, detail="Query không được để trống")
        
        # Thực hiện tìm kiếm
        results = search_service.search_documents(
            db=db,
            query=request.query,
            search_type=request.search_type,
            filters=request.filters,
            limit=request.limit
        )
        
        return SearchResponse(
            keyword_results=results.get('keyword_results', []),
            semantic_results=results.get('semantic_results', []),
            combined_results=results.get('combined_results', []),
            total_found=results.get('total_found', 0),
            query=request.query,
            search_type=request.search_type
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/quick")
async def quick_search(
    q: str = Query(..., description="Từ khóa tìm kiếm"),
    search_type: str = Query("both", description="Loại tìm kiếm: keyword, semantic, both"),
    year: Optional[int] = Query(None, description="Lọc theo năm"),
    document_type: Optional[str] = Query(None, description="Lọc theo loại tài liệu"),
    department: Optional[str] = Query(None, description="Lọc theo phòng ban"),
    limit: int = Query(10, description="Số kết quả tối đa"),
    db: Session = Depends(get_db)
):
    """
    Tìm kiếm nhanh với query parameters
    """
    try:
        if not q.strip():
            raise HTTPException(status_code=400, detail="Query không được để trống")
        
        # Chuẩn bị filters
        filters = {}
        if year:
            filters['year'] = year
        if document_type:
            filters['document_type'] = document_type
        if department:
            filters['department'] = department
        
        # Thực hiện tìm kiếm
        results = search_service.search_documents(
            db=db,
            query=q,
            search_type=search_type,
            filters=filters if filters else None,
            limit=limit
        )
        
        return {
            "query": q,
            "search_type": search_type,
            "filters": filters,
            "results": results.get('combined_results', []) if search_type == "both" 
                      else results.get('keyword_results', []) if search_type == "keyword"
                      else results.get('semantic_results', []),
            "total_found": results.get('total_found', 0)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/suggestions")
async def get_search_suggestions(
    q: str = Query(..., description="Từ khóa để gợi ý"),
    limit: int = Query(5, description="Số gợi ý tối đa"),
    db: Session = Depends(get_db)
):
    """
    Lấy gợi ý tìm kiếm dựa trên từ khóa
    """
    try:
        if len(q.strip()) < 2:
            return {"suggestions": []}
        
        # Tìm kiếm trong title và keywords
        from sqlalchemy import or_, func
        
        # Tìm trong title
        title_suggestions = db.query(Document.title).filter(
            Document.title.ilike(f"%{q}%")
        ).limit(limit).all()
        
        # Tìm trong keywords
        keyword_suggestions = db.query(DocumentMetadata.keywords).filter(
            func.array_to_string(DocumentMetadata.keywords, ' ').ilike(f"%{q}%")
        ).limit(limit).all()
        
        suggestions = []
        
        # Thêm title suggestions
        for title in title_suggestions:
            if title[0] not in suggestions:
                suggestions.append(title[0])
        
        # Thêm keyword suggestions
        for keywords in keyword_suggestions:
            if keywords[0]:
                for keyword in keywords[0]:
                    if q.lower() in keyword.lower() and keyword not in suggestions:
                        suggestions.append(keyword)
        
        return {
            "suggestions": suggestions[:limit]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/filters/options")
async def get_filter_options(db: Session = Depends(get_db)):
    """
    Lấy danh sách các tùy chọn cho bộ lọc
    """
    try:
        from sqlalchemy import func
        
        # Lấy danh sách năm
        years = db.query(Document.year).distinct().order_by(Document.year.desc()).all()
        year_options = [year[0] for year in years]
        
        # Lấy danh sách loại tài liệu
        doc_types = db.query(Document.document_type).distinct().all()
        type_options = [doc_type[0] for doc_type in doc_types]
        
        # Lấy danh sách phòng ban
        departments = db.query(DocumentMetadata.department).filter(
            DocumentMetadata.department.isnot(None)
        ).distinct().all()
        dept_options = [dept[0] for dept in departments if dept[0]]
        
        return {
            "years": year_options,
            "document_types": type_options,
            "departments": dept_options
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/semantic/similar/{document_id}")
async def get_similar_documents(
    document_id: int,
    limit: int = Query(5, description="Số tài liệu tương tự"),
    db: Session = Depends(get_db)
):
    """
    Tìm tài liệu tương tự dựa trên semantic similarity
    """
    try:
        # Lấy document
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
        
        if not document.ocr_text:
            return {"similar_documents": []}
        
        # Tìm kiếm tương tự
        similar_results = vector_service.search_similar(
            query=document.ocr_text[:500],  # Lấy 500 ký tự đầu làm query
            n_results=limit + 1,  # +1 để loại bỏ chính nó
            filters=None
        )
        
        # Loại bỏ chính document đó
        similar_docs = []
        for result in similar_results:
            if result['document_id'] != document_id:
                similar_docs.append({
                    'id': result['document_id'],
                    'similarity_score': result['similarity'],
                    'text_snippet': result['text'][:200] + "...",
                    'metadata': result['metadata']
                })
        
        return {
            "document_id": document_id,
            "similar_documents": similar_docs[:limit]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
