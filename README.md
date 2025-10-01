# Hệ thống Tìm kiếm Tài liệu Nội bộ - Đại học Đại Nam

## 📋 Mô tả
Hệ thống tìm kiếm tài liệu nội bộ sử dụng OCR và tìm kiếm ngữ nghĩa cho các quyết định của trường Đại học Đại Nam qua các năm.

## ✨ Tính năng chính
- **🔍 Tìm kiếm từ khóa**: Tìm kiếm chính xác theo từ khóa
- **🧠 Tìm kiếm ngữ nghĩa**: Tìm kiếm theo ý nghĩa và ngữ cảnh
- **📄 OCR tự động**: Chuyển đổi PDF thành text có thể tìm kiếm
- **📊 Thống kê**: Hiển thị số liệu tài liệu theo năm, loại
- **👁️ Xem nội dung**: Xem nội dung OCR của tài liệu
- **📥 Tải file**: Tải xuống file PDF gốc
- **🗑️ Quản lý**: Upload và xóa tài liệu

## 🛠️ Công nghệ sử dụng
- **Backend**: FastAPI, SQLAlchemy, PostgreSQL
- **OCR**: Tesseract OCR (hỗ trợ tiếng Việt)
- **Vector Search**: ChromaDB + Sentence Transformers
- **Frontend**: HTML/CSS/JavaScript
- **AI Model**: Vietnamese SBERT (keepitreal/vietnamese-sbert)

## 📦 Cài đặt

### 1. Yêu cầu hệ thống
- Python 3.8+
- PostgreSQL 12+
- Tesseract OCR
- Git

### 2. Clone repository
```bash
git clone <repository-url>
cd btlchuyendoiso
```

### 3. Cài đặt Python dependencies
```bash
pip install -r requirements.txt
```

### 4. Cài đặt Tesseract OCR

#### Windows:
1. Tải Tesseract từ: https://github.com/UB-Mannheim/tesseract/wiki
2. Cài đặt và thêm vào PATH
3. Tải thêm language pack tiếng Việt

#### Linux (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install tesseract-ocr tesseract-ocr-vie
```

#### macOS:
```bash
brew install tesseract tesseract-lang
```

### 5. Cài đặt PostgreSQL

#### Windows:
1. Tải PostgreSQL từ: https://www.postgresql.org/download/windows/
2. Cài đặt với password: `1234`
3. Tạo database `university_documents`

#### Linux (Ubuntu/Debian):
```bash
sudo apt install postgresql postgresql-contrib
sudo -u postgres psql
```

#### macOS:
```bash
brew install postgresql
brew services start postgresql
```

### 6. Tạo database
```sql
-- Kết nối PostgreSQL
psql -U postgres -h localhost

-- Tạo database
CREATE DATABASE university_documents;

-- Kết nối vào database
\c university_documents;

-- Tạo bảng documents
CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    document_type VARCHAR(100) NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER,
    file_path VARCHAR(500) NOT NULL UNIQUE,
    ocr_text TEXT,
    file_size INTEGER,
    page_count INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Tạo bảng document_metadata
CREATE TABLE document_metadata (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    category VARCHAR(100),
    keywords TEXT[],
    department VARCHAR(200),
    status VARCHAR(50) DEFAULT 'hiệu lực',
    summary TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### 7. Cấu hình môi trường
Tạo file `.env` (tùy chọn):
```env
DATABASE_URL=postgresql://postgres:1234@localhost:5432/university_documents
TESSERACT_PATH=tesseract
SECRET_KEY=your-secret-key-change-this
DEBUG=True
UPLOAD_DIR=uploads
CHROMA_PERSIST_DIRECTORY=./chroma_db
```

## 🚀 Chạy ứng dụng

### 1. Khởi động server
```bash
python run.py
```

### 2. Truy cập ứng dụng
- **Giao diện chính**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📁 Cấu trúc dự án
```
btlchuyendoiso/
├── main.py                 # FastAPI application
├── config.py              # Cấu hình hệ thống
├── run.py                 # Script chạy ứng dụng
├── requirements.txt       # Python dependencies
├── README.md             # Hướng dẫn này
├── models/               # Database models
│   ├── __init__.py
│   ├── database.py       # Database connection
│   └── document.py       # Document models
├── services/             # Business logic
│   ├── __init__.py
│   ├── ocr_service.py    # OCR processing
│   ├── vector_service.py # Vector database
│   └── search_service.py # Search functionality
├── api/                  # API endpoints
│   ├── __init__.py
│   ├── documents.py      # Document management
│   └── search.py         # Search endpoints
├── static/               # Frontend files
│   └── index.html        # Web interface
├── uploads/              # Uploaded files (tự tạo)
└── chroma_db/           # Vector database (tự tạo)
```

## 🎯 Sử dụng

### 1. Upload tài liệu
1. Truy cập http://localhost:8000
2. Chọn file PDF cần upload
3. Điền thông tin: tiêu đề, loại tài liệu, năm
4. Nhấn "Upload tài liệu"
5. Hệ thống tự động xử lý OCR và tạo embeddings

### 2. Tìm kiếm
- **Tìm kiếm từ khóa**: Nhập từ khóa chính xác
- **Tìm kiếm ngữ nghĩa**: Nhập câu hỏi tự nhiên
- **Tìm kiếm kết hợp**: Sử dụng cả hai phương pháp

### 3. Xem kết quả
- Xem danh sách tài liệu phù hợp
- Nhấn "👁️ Xem nội dung" để xem text OCR
- Nhấn "📥 Tải PDF" để tải file gốc
- Nhấn "🗑️ Xóa" để xóa tài liệu

### 4. Thống kê
- Xem tổng số tài liệu
- Phân bố theo năm và loại
- Dung lượng lưu trữ

## 🔧 Khắc phục sự cố

### Lỗi "Poppler not installed"
```bash
# Windows: Tải Poppler từ https://blog.alivate.com.au/poppler-windows/
# Thêm vào PATH: C:\poppler\bin

# Linux:
sudo apt install poppler-utils

# macOS:
brew install poppler
```

### Lỗi kết nối database
1. Kiểm tra PostgreSQL đang chạy
2. Kiểm tra password: `1234`
3. Kiểm tra database `university_documents` đã tạo

### Lỗi Tesseract
1. Kiểm tra Tesseract đã cài đặt: `tesseract --version`
2. Kiểm tra language pack tiếng Việt
3. Thêm vào PATH nếu cần

### Lỗi dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## 📊 API Endpoints

### Documents
- `GET /api/documents` - Lấy danh sách tài liệu
- `POST /api/documents` - Upload tài liệu mới
- `GET /api/documents/{id}` - Lấy thông tin tài liệu
- `GET /api/documents/{id}/content` - Lấy nội dung OCR
- `GET /api/documents/{id}/download` - Tải file PDF
- `DELETE /api/documents/{id}` - Xóa tài liệu
- `GET /api/documents/stats/overview` - Thống kê tổng quan

### Search
- `GET /api/search/quick` - Tìm kiếm nhanh
- `GET /api/search/advanced` - Tìm kiếm nâng cao
- `GET /api/search/filters/options` - Lấy tùy chọn filter

## 🎨 Giao diện
- **Màu chính**: Xanh dương (#21409a) và Cam lửa (#f37321)
- **Responsive**: Tương thích mobile và desktop
- **Modern UI**: Gradient, shadow, animation

## 📝 Ghi chú
- Hệ thống hỗ trợ tối đa ~10 tài liệu PDF
- OCR hoạt động tốt với PDF scan chất lượng cao
- Vector search sử dụng model Vietnamese SBERT
- Dữ liệu được lưu trữ local (PostgreSQL + ChromaDB)

## 🤝 Đóng góp
1. Fork repository
2. Tạo feature branch
3. Commit changes
4. Push to branch
5. Tạo Pull Request

## 📄 License
MIT License - Xem file LICENSE để biết thêm chi tiết.

## 📞 Hỗ trợ
Nếu gặp vấn đề, vui lòng tạo issue trên GitHub hoặc liên hệ team phát triển.

---
**Đại học Đại Nam** - Hệ thống Tìm kiếm Tài liệu Nội bộ v1.0