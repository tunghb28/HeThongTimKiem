#!/usr/bin/env python3
"""
Script chạy ứng dụng
"""

import uvicorn

if __name__ == "__main__":
    print("🚀 Khởi động Hệ thống Tìm kiếm Tài liệu - Đại học Đại Nam")
    print("=" * 60)
    print(f"🌐 Server: http://localhost:8000")
    print(f"📚 API Docs: http://localhost:8000/docs")
    print(f"📖 ReDoc: http://localhost:8000/redoc")
    print("=" * 60)
    
    try:
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
    except Exception as e:
        print(f"❌ Lỗi khởi động: {e}")
        print("\n🔧 Hướng dẫn khắc phục:")
        print("1. Cài đặt dependencies: pip install -r requirements.txt")
        print("2. Tạo database PostgreSQL: university_documents")
        print("3. Kiểm tra Tesseract OCR đã cài đặt")
