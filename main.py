from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import os
from contextlib import asynccontextmanager

from models.database import engine, Base
from api.documents import router as documents_router
from api.search import router as search_router
from api.recommendations import router as recommendations_router
from config import settings

# Tạo database tables
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    Base.metadata.create_all(bind=engine)
    
    # Tạo thư mục uploads
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    yield
    
    # Shutdown
    pass

# Tạo FastAPI app
app = FastAPI(
    title="Hệ thống Tìm kiếm Tài liệu Nội bộ - Đại học Đại Nam",
    description="Hệ thống tìm kiếm tài liệu sử dụng OCR và tìm kiếm ngữ nghĩa",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Trong production nên hạn chế
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(recommendations_router)

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """
    Trang chủ - giao diện web
    """
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Hệ thống Tìm kiếm Tài liệu - Đại học Đại Nam</title>
            <meta charset="utf-8">
            <style>
                body { font-family: Arial, sans-serif; margin: 40px; }
                .container { max-width: 800px; margin: 0 auto; }
                .header { text-align: center; color: #2c3e50; }
                .api-link { 
                    display: inline-block; 
                    margin: 10px; 
                    padding: 10px 20px; 
                    background: linear-gradient(135deg, #21409a 0%, #f37321 100%); 
                    color: white; 
                    text-decoration: none; 
                    border-radius: 5px; 
                }
                .api-link:hover { background: linear-gradient(135deg, #1a3377 0%, #e0661a 100%); }
            </style>
        </head>
        <body>
            <div class="container">
                <h1 class="header">Hệ thống Tìm kiếm Tài liệu Nội bộ</h1>
                <h2 class="header">Đại học Đại Nam</h2>
                
                <p style="text-align: center; font-size: 18px; color: #7f8c8d;">
                    Hệ thống tìm kiếm tài liệu sử dụng OCR và tìm kiếm ngữ nghĩa
                </p>
                
                <div style="text-align: center; margin: 40px 0;">
                    <a href="/docs" class="api-link">📚 API Documentation</a>
                    <a href="/redoc" class="api-link">📖 ReDoc</a>
                </div>
                
                <div style="background: #ecf0f1; padding: 20px; border-radius: 10px; margin: 20px 0;">
                    <h3>🚀 Tính năng chính:</h3>
                    <ul>
                        <li><strong>OCR:</strong> Chuyển đổi PDF thành text có thể tìm kiếm</li>
                        <li><strong>Tìm kiếm từ khóa:</strong> Tìm kiếm chính xác theo từ khóa</li>
                        <li><strong>Tìm kiếm ngữ nghĩa:</strong> Tìm kiếm theo ý nghĩa và ngữ cảnh</li>
                        <li><strong>Quản lý tài liệu:</strong> Phân loại theo năm, loại quyết định</li>
                    </ul>
                </div>
                
                <div style="background: #e8f5e8; padding: 20px; border-radius: 10px; margin: 20px 0;">
                    <h3>📋 Hướng dẫn sử dụng:</h3>
                    <ol>
                        <li>Truy cập <a href="/docs">API Documentation</a> để xem các endpoint</li>
                        <li>Upload tài liệu PDF qua endpoint <code>/api/documents/upload</code></li>
                        <li>Tìm kiếm tài liệu qua endpoint <code>/api/search/</code></li>
                        <li>Xem thống kê qua endpoint <code>/api/documents/stats/overview</code></li>
                    </ol>
                </div>
                
                <div style="text-align: center; margin: 40px 0; color: #7f8c8d;">
                    <p>Phiên bản 1.0.0 | Đại học Đại Nam</p>
                </div>
            </div>
        </body>
        </html>
        """)

@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    return {
        "status": "healthy",
        "message": "Hệ thống hoạt động bình thường",
        "version": "1.0.0"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app", 
        host="0.0.0.0", 
        port=8000, 
        reload=settings.DEBUG
    )
