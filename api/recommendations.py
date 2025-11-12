
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from models.database import get_db
from services.recommendation_service import RecommendationService

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])

recommendation_service = RecommendationService()


@router.get("/")
async def get_recommendations(
    query: Optional[str] = Query(None, description="Từ khóa tìm kiếm để gợi ý tương tự"),
    limit: int = Query(5, ge=1, le=20, description="Số lượng gợi ý tối đa"),
    db: Session = Depends(get_db)
):
    """
    Lấy danh sách tài liệu gợi ý
    """
    try:
        recommendations = recommendation_service.get_recommendations(db, query, limit)
        return {
            "success": True,
            "data": recommendations,
            "total": len(recommendations),
            "query": query
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi lấy gợi ý: {str(e)}")


@router.get("/trending")
async def get_trending_topics(
    limit: int = Query(10, ge=1, le=50, description="Số lượng chủ đề trending"),
    db: Session = Depends(get_db)
):
    """
    Lấy danh sách chủ đề trending từ keywords
    """
    try:
        trending = recommendation_service.get_trending_topics(db, limit)
        return {
            "success": True,
            "data": trending,
            "total": len(trending)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi lấy trending topics: {str(e)}")


@router.get("/similar/{document_id}")
async def get_similar_documents(
    document_id: int,
    limit: int = Query(5, ge=1, le=20, description="Số lượng tài liệu tương tự"),
    db: Session = Depends(get_db)
):
    """
    Lấy danh sách tài liệu tương tự với tài liệu hiện tại
    """
    try:
        suggestions = recommendation_service.get_document_suggestions(db, document_id, limit)
        return {
            "success": True,
            "data": suggestions,
            "total": len(suggestions),
            "document_id": document_id
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi lấy tài liệu tương tự: {str(e)}")


@router.get("/smart")
async def get_smart_recommendations(
    user_preferences: Optional[str] = Query(None, description="Sở thích người dùng"),
    recent_searches: Optional[str] = Query(None, description="Tìm kiếm gần đây (phân cách bằng dấu phẩy)"),
    limit: int = Query(8, ge=1, le=20, description="Số lượng gợi ý thông minh"),
    db: Session = Depends(get_db)
):
    """
    Lấy gợi ý thông minh dựa trên sở thích và lịch sử
    """
    try:
        # Tạo query tổng hợp từ preferences và recent searches
        combined_query = ""
        if user_preferences:
            combined_query += user_preferences
        if recent_searches:
            recent_terms = [term.strip() for term in recent_searches.split(",") if term.strip()]
            combined_query += " " + " ".join(recent_terms)
        
        recommendations = recommendation_service.get_recommendations(
            db, 
            combined_query.strip() if combined_query else None, 
            limit
        )
        
        return {
            "success": True,
            "data": recommendations,
            "total": len(recommendations),
            "user_preferences": user_preferences,
            "recent_searches": recent_searches
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi gợi ý thông minh: {str(e)}")
