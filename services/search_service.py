from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from models.document import Document, DocumentMetadata
from .vector_service import VectorService
import logging
import re

logger = logging.getLogger(__name__)

class SearchService:
    def __init__(self, vector_service: VectorService):
        self.vector_service = vector_service
    
    def search_documents(
        self, 
        db: Session, 
        query: str, 
        search_type: str = "both",  # "keyword", "semantic", "both"
        filters: Optional[Dict] = None,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        Tìm kiếm tài liệu với nhiều phương thức
        
        Args:
            db: Database session
            query: Câu truy vấn
            search_type: Loại tìm kiếm
            filters: Bộ lọc
            limit: Số kết quả tối đa
            
        Returns:
            Dict chứa kết quả tìm kiếm
        """
        results = {
            'keyword_results': [],
            'semantic_results': [],
            'combined_results': [],
            'total_found': 0
        }
        
        try:
            # Tìm kiếm từ khóa
            if search_type in ["keyword", "both"]:
                results['keyword_results'] = self._keyword_search(db, query, filters, limit)
            
            # Tìm kiếm ngữ nghĩa
            if search_type in ["semantic", "both"]:
                results['semantic_results'] = self._semantic_search(query, filters, limit)
            
            # Kết hợp kết quả
            if search_type == "both":
                results['combined_results'] = self._combine_results(
                    results['keyword_results'], 
                    results['semantic_results']
                )
                results['total_found'] = len(results['combined_results'])
            elif search_type == "keyword":
                results['total_found'] = len(results['keyword_results'])
            else:
                results['total_found'] = len(results['semantic_results'])
            
            logger.info(f"Tìm kiếm '{query}' - Loại: {search_type} - Kết quả: {results['total_found']}")
            
        except Exception as e:
            logger.error(f"Lỗi khi tìm kiếm: {str(e)}")
            results['error'] = str(e)
        
        return results
    
    def _keyword_search(
        self, 
        db: Session, 
        query: str, 
        filters: Optional[Dict] = None, 
        limit: int = 20
    ) -> List[Dict]:
        """
        Tìm kiếm từ khóa trong database
        """
        try:
            # Tách query thành các từ khóa
            keywords = self._extract_keywords(query)
            
            # Xây dựng query SQL
            db_query = db.query(Document).join(DocumentMetadata, isouter=True)
            
            # Tìm kiếm trong title và ocr_text
            search_conditions = []
            for keyword in keywords:
                search_conditions.append(
                    or_(
                        Document.title.ilike(f"%{keyword}%"),
                        Document.ocr_text.ilike(f"%{keyword}%")
                    )
                )
            
            if search_conditions:
                db_query = db_query.filter(or_(*search_conditions))
            
            # Áp dụng filters
            if filters:
                if filters.get('year'):
                    db_query = db_query.filter(Document.year == filters['year'])
                if filters.get('document_type'):
                    db_query = db_query.filter(Document.document_type == filters['document_type'])
                if filters.get('department'):
                    db_query = db_query.filter(DocumentMetadata.department.ilike(f"%{filters['department']}%"))
            
            # Thực hiện query
            documents = db_query.limit(limit).all()
            
            # Chuyển đổi kết quả
            results = []
            for doc in documents:
                result = {
                    'id': doc.id,
                    'title': doc.title,
                    'document_type': doc.document_type,
                    'year': doc.year,
                    'month': doc.month,
                    'department': doc.document_metadata.department if doc.document_metadata else None,
                    'summary': doc.document_metadata.summary if doc.document_metadata else None,
                    'relevance_score': self._calculate_keyword_relevance(doc, keywords),
                    'search_type': 'keyword'
                }
                results.append(result)
            
            # Sắp xếp theo relevance score
            results.sort(key=lambda x: x['relevance_score'], reverse=True)
            
            return results
            
        except Exception as e:
            logger.error(f"Lỗi keyword search: {str(e)}")
            return []
    
    def _semantic_search(
        self, 
        query: str, 
        filters: Optional[Dict] = None, 
        limit: int = 20
    ) -> List[Dict]:
        """
        Tìm kiếm ngữ nghĩa sử dụng vector embeddings
        """
        try:
            # Tìm kiếm trong vector database
            vector_results = self.vector_service.search_similar(query, limit, filters)
            
            # Chuyển đổi kết quả
            results = []
            for result in vector_results:
                doc_result = {
                    'id': result['document_id'],
                    'chunk_index': result['chunk_index'],
                    'text': result['text'],
                    'similarity_score': result['similarity'],
                    'metadata': result['metadata'],
                    'search_type': 'semantic'
                }
                results.append(doc_result)
            
            return results
            
        except Exception as e:
            logger.error(f"Lỗi semantic search: {str(e)}")
            return []
    
    def _combine_results(
        self, 
        keyword_results: List[Dict], 
        semantic_results: List[Dict]
    ) -> List[Dict]:
        """
        Kết hợp kết quả từ keyword và semantic search
        """
        combined = []
        
        # Tạo dict để track documents đã có
        seen_docs = {}
        
        # Thêm keyword results (ưu tiên cao hơn)
        for result in keyword_results:
            doc_id = result['id']
            if doc_id not in seen_docs:
                result['combined_score'] = result['relevance_score'] * 0.7  # Weight cho keyword
                combined.append(result)
                seen_docs[doc_id] = True
        
        # Thêm semantic results
        for result in semantic_results:
            doc_id = result['id']
            if doc_id not in seen_docs:
                # Lấy thông tin document từ metadata
                doc_result = {
                    'id': doc_id,
                    'title': result['metadata'].get('title', ''),
                    'document_type': result['metadata'].get('document_type', ''),
                    'year': result['metadata'].get('year', ''),
                    'department': result['metadata'].get('department', ''),
                    'text': result['text'],
                    'combined_score': result['similarity_score'] * 0.3,  # Weight cho semantic
                    'search_type': 'semantic'
                }
                combined.append(doc_result)
                seen_docs[doc_id] = True
            else:
                # Cập nhật score cho document đã có
                for item in combined:
                    if item['id'] == doc_id:
                        item['combined_score'] += result['similarity_score'] * 0.3
                        break
        
        # Sắp xếp theo combined score
        combined.sort(key=lambda x: x['combined_score'], reverse=True)
        
        return combined
    
    def _extract_keywords(self, query: str) -> List[str]:
        """
        Trích xuất từ khóa từ query
        """
        # Loại bỏ dấu câu và chuyển thành lowercase
        cleaned = re.sub(r'[^\w\s]', ' ', query.lower())
        
        # Tách thành từ
        words = cleaned.split()
        
        # Loại bỏ stop words tiếng Việt
        stop_words = {
            'của', 'và', 'trong', 'với', 'từ', 'đến', 'về', 'cho', 'được', 'là', 'có', 'đã', 'sẽ', 'đang',
            'theo', 'như', 'khi', 'nếu', 'để', 'mà', 'này', 'đó', 'này', 'các', 'một', 'hai', 'ba',
            'năm', 'tháng', 'ngày', 'giờ', 'phút', 'giây', 'trường', 'đại', 'học', 'sinh', 'viên'
        }
        
        keywords = [word for word in words if word not in stop_words and len(word) > 2]
        
        return keywords
    
    def _calculate_keyword_relevance(self, document: Document, keywords: List[str]) -> float:
        """
        Tính điểm relevance cho keyword search
        """
        score = 0.0
        text = f"{document.title} {document.ocr_text or ''}".lower()
        
        for keyword in keywords:
            # Đếm số lần xuất hiện
            count = text.count(keyword.lower())
            if count > 0:
                # Điểm cao hơn nếu từ khóa xuất hiện trong title
                if keyword.lower() in document.title.lower():
                    score += count * 2
                else:
                    score += count
        
        # Normalize score
        return min(score / len(keywords), 1.0) if keywords else 0.0
    
    def get_document_by_id(self, db: Session, document_id: int) -> Optional[Dict]:
        """
        Lấy thông tin chi tiết của một document
        """
        try:
            document = db.query(Document).filter(Document.id == document_id).first()
            if not document:
                return None
            
            return {
                'id': document.id,
                'title': document.title,
                'document_type': document.document_type,
                'year': document.year,
                'month': document.month,
                'file_path': document.file_path,
                'ocr_text': document.ocr_text,
                'file_size': document.file_size,
                'page_count': document.page_count,
                'created_at': document.created_at,
                'metadata': {
                    'category': document.document_metadata.category if document.document_metadata else None,
                    'keywords': document.document_metadata.keywords if document.document_metadata else [],
                    'department': document.document_metadata.department if document.document_metadata else None,
                    'status': document.document_metadata.status if document.document_metadata else None,
                    'summary': document.document_metadata.summary if document.document_metadata else None
                } if document.document_metadata else None
            }
            
        except Exception as e:
            logger.error(f"Lỗi khi lấy document {document_id}: {str(e)}")
            return None
