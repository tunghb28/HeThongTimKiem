import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import numpy as np
import logging
from typing import List, Dict, Any
from config import settings

logger = logging.getLogger(__name__)

class VectorService:
    def __init__(self):
        # Khởi tạo ChromaDB
        self.client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIRECTORY,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Khởi tạo model embedding cho tiếng Việt
        self.model = SentenceTransformer('keepitreal/vietnamese-sbert')
        
        # Tạo collection
        self.collection = self.client.get_or_create_collection(
            name="university_documents",
            metadata={"hnsw:space": "cosine"}
        )
        
        logger.info("VectorService đã được khởi tạo")
    
    def add_document(self, document_id: int, text: str, metadata: Dict[str, Any]) -> bool:
        """
        Thêm document vào vector database
        
        Args:
            document_id: ID của document
            text: Nội dung text
            metadata: Metadata của document
            
        Returns:
            bool: True nếu thành công
        """
        try:
            # Chia text thành chunks
            chunks = self._split_text_into_chunks(text)
            
            # Tạo embeddings cho từng chunk
            embeddings = self.model.encode(chunks)
            
            # Chuẩn bị data cho ChromaDB
            ids = [f"{document_id}_{i}" for i in range(len(chunks))]
            metadatas = []
            
            for i, chunk in enumerate(chunks):
                chunk_metadata = {
                    "document_id": document_id,
                    "chunk_index": i,
                    "title": metadata.get("title", ""),
                    "year": metadata.get("year", ""),
                    "document_type": metadata.get("document_type", ""),
                    "department": metadata.get("department", "")
                }
                metadatas.append(chunk_metadata)
            
            # Thêm vào ChromaDB
            self.collection.add(
                embeddings=embeddings.tolist(),
                documents=chunks,
                metadatas=metadatas,
                ids=ids
            )
            
            logger.info(f"Đã thêm document {document_id} với {len(chunks)} chunks")
            return True
            
        except Exception as e:
            logger.error(f"Lỗi khi thêm document {document_id}: {str(e)}")
            return False
    
    def search_similar(self, query: str, n_results: int = 10, filters: Dict = None) -> List[Dict]:
        """
        Tìm kiếm tương tự dựa trên semantic similarity
        
        Args:
            query: Câu truy vấn
            n_results: Số kết quả trả về
            filters: Bộ lọc (year, document_type, etc.)
            
        Returns:
            List[Dict]: Danh sách kết quả tìm kiếm
        """
        try:
            # Tạo embedding cho query
            query_embedding = self.model.encode([query])
            
            # Chuẩn bị where clause cho filters
            where_clause = {}
            if filters:
                for key, value in filters.items():
                    if value:
                        where_clause[key] = value
            
            # Tìm kiếm
            results = self.collection.query(
                query_embeddings=query_embedding.tolist(),
                n_results=n_results,
                where=where_clause if where_clause else None
            )
            
            # Xử lý kết quả
            search_results = []
            if results['documents'] and results['documents'][0]:
                for i in range(len(results['documents'][0])):
                    result = {
                        'document_id': results['metadatas'][0][i]['document_id'],
                        'chunk_index': results['metadatas'][0][i]['chunk_index'],
                        'text': results['documents'][0][i],
                        'similarity': 1 - results['distances'][0][i],  # Convert distance to similarity
                        'metadata': results['metadatas'][0][i]
                    }
                    search_results.append(result)
            
            logger.info(f"Tìm thấy {len(search_results)} kết quả cho query: {query}")
            return search_results
            
        except Exception as e:
            logger.error(f"Lỗi khi tìm kiếm: {str(e)}")
            return []
    
    def delete_document(self, document_id: int) -> bool:
        """
        Xóa document khỏi vector database
        
        Args:
            document_id: ID của document cần xóa
            
        Returns:
            bool: True nếu thành công
        """
        try:
            # Tìm tất cả chunks của document
            results = self.collection.get(
                where={"document_id": document_id}
            )
            
            if results['ids']:
                # Xóa tất cả chunks
                self.collection.delete(ids=results['ids'])
                logger.info(f"Đã xóa document {document_id} với {len(results['ids'])} chunks")
            
            return True
            
        except Exception as e:
            logger.error(f"Lỗi khi xóa document {document_id}: {str(e)}")
            return False
    
    def _split_text_into_chunks(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Chia text thành các chunks nhỏ hơn
        
        Args:
            text: Text cần chia
            chunk_size: Kích thước mỗi chunk
            overlap: Số ký tự overlap giữa các chunks
            
        Returns:
            List[str]: Danh sách chunks
        """
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Tìm vị trí kết thúc phù hợp (cuối câu hoặc đoạn)
            if end < len(text):
                # Tìm dấu chấm câu gần nhất
                for i in range(end, max(start + chunk_size - 100, start), -1):
                    if text[i] in '.!?':
                        end = i + 1
                        break
                
                # Nếu không tìm thấy, tìm khoảng trắng
                if end == start + chunk_size:
                    for i in range(end, max(start + chunk_size - 50, start), -1):
                        if text[i] == ' ':
                            end = i
                            break
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - overlap
            if start >= len(text):
                break
        
        return chunks
    
    def get_collection_stats(self) -> Dict:
        """
        Lấy thống kê về collection
        """
        try:
            count = self.collection.count()
            return {
                'total_chunks': count,
                'collection_name': self.collection.name
            }
        except Exception as e:
            logger.error(f"Lỗi khi lấy thống kê: {str(e)}")
            return {'total_chunks': 0, 'collection_name': 'unknown'}
