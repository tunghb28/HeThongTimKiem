
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Dict, Any
from loguru import logger
import random
from datetime import datetime, timedelta

from models.document import Document, DocumentMetadata
from services.vector_service import VectorService
from services.search_service import SearchService


class RecommendationService:
    def __init__(self, vector_service: VectorService = None, search_service: SearchService = None):
        self.vector_service = vector_service or VectorService()
        self.search_service = search_service or SearchService(self.vector_service)
        
    def get_recommendations(self, db: Session, user_query: str = None, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Lấy danh sách tài liệu gợi ý
        """
        try:
            recommendations = []
            
            # 1. Gợi ý dựa trên tài liệu mới nhất
            recent_docs = self._get_recent_documents(db, limit=2)
            recommendations.extend(recent_docs)
            
            # 2. Gợi ý dựa trên tài liệu phổ biến (có nhiều từ khóa)
            popular_docs = self._get_popular_documents(db, limit=2)
            recommendations.extend(popular_docs)
            
            # 3. Gợi ý dựa trên semantic similarity nếu có query
            if user_query and user_query.strip():
                similar_docs = self._get_semantic_recommendations(db, user_query, limit=3)
                recommendations.extend(similar_docs)
            
            # 4. Gợi ý ngẫu nhiên từ các tài liệu khác
            random_docs = self._get_random_documents(db, limit=2)
            recommendations.extend(random_docs)
            
            # Loại bỏ trùng lặp và giới hạn số lượng
            seen_ids = set()
            unique_recommendations = []
            
            for rec in recommendations:
                if rec['id'] not in seen_ids:
                    seen_ids.add(rec['id'])
                    unique_recommendations.append(rec)
                    if len(unique_recommendations) >= limit:
                        break
            
            logger.info(f"Tạo {len(unique_recommendations)} gợi ý tài liệu")
            return unique_recommendations
            
        except Exception as e:
            logger.error(f"Lỗi tạo gợi ý: {e}")
            return []
    
    def _get_recent_documents(self, db: Session, limit: int = 2) -> List[Dict[str, Any]]:
        """Lấy tài liệu mới nhất"""
        try:
            recent_docs = db.query(Document).order_by(desc(Document.created_at)).limit(limit).all()
            return [self._format_recommendation(doc, "Mới nhất") for doc in recent_docs]
        except Exception as e:
            logger.error(f"Lỗi lấy tài liệu mới: {e}")
            return []
    
    def _get_popular_documents(self, db: Session, limit: int = 2) -> List[Dict[str, Any]]:
        """Lấy tài liệu phổ biến (có nhiều keywords)"""
        try:
            # Tài liệu có nhiều keywords nhất
            popular_docs = db.query(Document).join(DocumentMetadata).filter(
                DocumentMetadata.keywords.isnot(None)
            ).order_by(
                func.array_length(DocumentMetadata.keywords, 1).desc()
            ).limit(limit).all()
            
            if not popular_docs:
                # Fallback: tài liệu có page_count cao
                popular_docs = db.query(Document).order_by(desc(Document.page_count)).limit(limit).all()
            
            return [self._format_recommendation(doc, "Phổ biến") for doc in popular_docs]
        except Exception as e:
            logger.error(f"Lỗi lấy tài liệu phổ biến: {e}")
            return []
    
    def _get_semantic_recommendations(self, db: Session, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Lấy gợi ý dựa trên semantic similarity"""
        try:
            # Sử dụng vector search để tìm tài liệu tương tự
            search_results = self.search_service.semantic_search(db, query, limit=limit)
            return [self._format_recommendation(doc, "Tương tự") for doc in search_results]
        except Exception as e:
            logger.error(f"Lỗi semantic recommendation: {e}")
            return []
    
    def _get_random_documents(self, db: Session, limit: int = 2) -> List[Dict[str, Any]]:
        """Lấy tài liệu ngẫu nhiên"""
        try:
            total_docs = db.query(Document).count()
            if total_docs == 0:
                return []
            
            # Lấy random offset
            random_offset = random.randint(0, max(0, total_docs - limit))
            random_docs = db.query(Document).offset(random_offset).limit(limit).all()
            
            return [self._format_recommendation(doc, "Ngẫu nhiên") for doc in random_docs]
        except Exception as e:
            logger.error(f"Lỗi lấy tài liệu ngẫu nhiên: {e}")
            return []
    
    def _format_recommendation(self, document: Document, reason: str) -> Dict[str, Any]:
        """Format tài liệu thành gợi ý"""
        return {
            'id': document.id,
            'title': document.title,
            'document_type': document.document_type,
            'year': document.year,
            'month': document.month,
            'file_path': document.file_path,
            'file_size': document.file_size,
            'page_count': document.page_count,
            'created_at': document.created_at,
            'reason': reason,
            'metadata': {
                'category': document.document_metadata.category if document.document_metadata else None,
                'keywords': document.document_metadata.keywords if document.document_metadata else [],
                'department': document.document_metadata.department if document.document_metadata else None,
                'status': document.document_metadata.status if document.document_metadata else None,
                'summary': document.document_metadata.summary if document.document_metadata else None
            } if document.document_metadata else None
        }
    
    def get_trending_topics(self, db: Session, limit: int = 10) -> List[Dict[str, Any]]:
        """Lấy các chủ đề trending từ keywords"""
        try:
            # Lấy tất cả keywords và đếm tần suất
            keywords_query = db.query(
                func.unnest(DocumentMetadata.keywords).label('keyword'),
                func.count().label('count')
            ).join(Document).group_by(
                func.unnest(DocumentMetadata.keywords)
            ).order_by(desc('count')).limit(limit).all()
            
            trending = []
            for keyword, count in keywords_query:
                trending.append({
                    'keyword': keyword,
                    'count': count,
                    'trend_score': min(count * 10, 100)  # Normalize to 0-100
                })
            
            logger.info(f"Tìm thấy {len(trending)} chủ đề trending")
            return trending
            
        except Exception as e:
            logger.error(f"Lỗi lấy trending topics: {e}")
            return []
    
    def get_document_suggestions(self, db: Session, document_id: int, limit: int = 5) -> List[Dict[str, Any]]:
        """Gợi ý tài liệu tương tự với tài liệu hiện tại"""
        try:
            # Lấy tài liệu hiện tại
            current_doc = db.query(Document).filter(Document.id == document_id).first()
            if not current_doc:
                return []
            
            # Tìm tài liệu cùng loại và năm
            similar_docs = db.query(Document).filter(
                Document.id != document_id,
                Document.document_type == current_doc.document_type,
                Document.year == current_doc.year
            ).limit(limit).all()
            
            if len(similar_docs) < limit:
                # Bổ sung tài liệu cùng loại
                additional_docs = db.query(Document).filter(
                    Document.id != document_id,
                    Document.document_type == current_doc.document_type
                ).limit(limit - len(similar_docs)).all()
                similar_docs.extend(additional_docs)
            
            return [self._format_recommendation(doc, "Cùng loại") for doc in similar_docs[:limit]]
            
        except Exception as e:
            logger.error(f"Lỗi gợi ý tài liệu tương tự: {e}")
            return []
