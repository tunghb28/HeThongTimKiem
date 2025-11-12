import argparse
import os
from services.ocr_service import OCRService


def main():
    """
    Script quét tài liệu (PDF hoặc ảnh) và lưu văn bản ra file .txt.

    Sử dụng:
      python scan_document.py <path_to_file> [--output_dir OUTPUT]

    """
    parser = argparse.ArgumentParser(description="Quét một tài liệu PDF/ảnh và lưu văn bản ra file .txt.")
    parser.add_argument("path", type=str, help="Đường dẫn đến file PDF hoặc ảnh cần quét.")
    parser.add_argument("--output_dir", type=str, default=None, help="Thư mục đầu ra để lưu file .txt (tùy chọn). Mặc định là cùng thư mục với file input.")

    args = parser.parse_args()

    path = args.path
    output_dir = args.output_dir

    if not os.path.exists(path):
        print(f"Lỗi: File không tồn tại tại đường dẫn '{path}'")
        return

    # Khởi tạo OCR service
    ocr = OCRService()

    ext = os.path.splitext(path)[1].lower()
    if ext == '.pdf':
        result = ocr.extract_text_from_pdf(path)
    elif ext in ['.jpg', '.jpeg', '.png', '.tif', '.tiff']:
        result = ocr.extract_text_from_image(path)
    elif ext in ['.docx', '.doc']:
        result = ocr.extract_text_from_word(path)
    else:
        print(f"Định dạng không được hỗ trợ: {ext}")
        return

    if not result.get('success'):
        print(f"OCR thất bại: {result.get('error')}")
        return

    text = result.get('text', '')
    base = os.path.splitext(os.path.basename(path))[0]

    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        out_path = os.path.join(output_dir, f"{base}.txt")
    else:
        out_path = os.path.join(os.path.dirname(path), f"{base}.txt")

    try:
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f"Đã lưu văn bản vào: {out_path}")
    except Exception as e:
        print(f"Lỗi khi lưu file: {e}")


if __name__ == '__main__':
    main()
