# Download-Image Tool v2.0 🚀

Công cụ tự động tải ảnh từ Google Sheets với hiệu suất cao, hỗ trợ tải đồng thời và retry logic thông minh.

## ✨ Tính năng chính

- **Tích hợp Google Sheets**: Đọc danh sách sản phẩm trực tiếp từ Google Sheets
- **Tải đồng thời**: Hỗ trợ multi-threading để tải nhiều ảnh cùng lúc
- **Retry thông minh**: Tự động thử lại với exponential backoff khi lỗi
- **Connection pooling**: Tối ưu hiệu suất với HTTP connection pooling
- **Progress tracking**: Hiển thị tiến độ realtime với progress bar
- **UTF-8 support**: Hỗ trợ đầy đủ tiếng Việt trên mọi nền tảng
- **Batch processing**: Ghi kết quả theo batch để tối ưu Google Sheets API

## 📋 Yêu cầu hệ thống

- Python 3.8+
- Tài khoản Google với quyền truy cập Google Sheets API
- Service Account credentials (JSON file)

## 🚀 Cài đặt

### 1. Clone repository

```bash
git clone <repository-url>
cd download-image
```

### 2. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

### 3. Cấu hình Google Sheets API

1. Tạo project trên [Google Cloud Console](https://console.cloud.google.com/)
2. Enable Google Sheets API
3. Tạo Service Account và tải credentials JSON
4. Đặt file credentials vào thư mục gốc với tên `credentials.json`
5. Share Google Sheet của bạn với email của Service Account

### 4. Cấu hình ứng dụng

Copy file config mẫu và điền thông tin:

```bash
cp config.ini.sample config.ini
```

Chỉnh sửa `config.ini` với thông tin của bạn:

```ini
[GOOGLE_SHEET]
sheet_id = YOUR_SHEET_ID_HERE
id_sheet_input = 0
id_sheet_output = 123456789
credentials_file = credentials.json

[OUTPUT]
folder_path = output

[DOWNLOAD]
max_workers = 5
timeout = 30
```

## 📊 Cấu trúc Google Sheet

### Input Sheet (Sheet đầu vào)

| Column A (Platform) | Column B (Product ID) | Column L (Image Links) |
|--------------------|-----------------------|------------------------|
| shopee | 12345 | https://img1.jpg;https://img2.jpg;https://img3.jpg |
| lazada | 67890 | https://img4.jpg;https://img5.jpg |

**Lưu ý**: Image links phân cách bằng dấu `;`

### Output Sheet (Sheet kết quả)

Tự động được tạo với các cột:

| Platform | Product ID | Folder Path |
|----------|------------|-------------|
| shopee | 12345 | /path/to/output/12345 |
| lazada | 67890 | /path/to/output/67890 |

## 💻 Sử dụng

### Chạy công cụ

```bash
python main.py
```

### Cấu trúc thư mục output

```
output/
├── 12345/          # Product ID
│   ├── 001.jpg     # Image 1
│   ├── 002.jpg     # Image 2
│   └── 003.jpg     # Image 3
└── 67890/
    ├── 001.jpg
    └── 002.jpg
```

## 🎯 Các tính năng tối ưu

### 1. Connection Pooling
- Tái sử dụng kết nối HTTP
- Giảm latency và tăng tốc độ

### 2. Concurrent Downloads
- Tải nhiều ảnh đồng thời
- Cấu hình `max_workers` để điều chỉnh

### 3. Smart Retry Logic
- Exponential backoff
- Tự động retry khi timeout hoặc lỗi network

### 4. Skip Processed Items
- Tự động bỏ qua sản phẩm đã tải
- Kiểm tra output sheet trước khi tải

### 5. Batch Updates
- Ghi kết quả theo batch
- Tối ưu Google Sheets API quota

## ⚙️ Cấu hình nâng cao

### Tối ưu hiệu suất

```ini
[DOWNLOAD]
max_workers = 10        # Tăng để tải nhanh hơn (cẩn thận với rate limit)
timeout = 60            # Tăng cho connection chậm
chunk_size = 16384      # Tăng cho file lớn
max_retries = 5         # Tăng cho network không ổn định

[BATCH]
size = 20               # Tăng để ghi Google Sheets nhanh hơn
```

### Custom Column Mapping

```ini
[COLUMNS]
platform = A        # Hoặc 1
product_id = B      # Hoặc 2
image_links = M     # Hoặc 13
```

## 📝 Logging

Logs được lưu tại `logs/downloadimage.log` và tự động xóa khi chạy thành công.

### Log levels:
- INFO: Thông tin chung
- WARNING: Cảnh báo (download thất bại một phần)
- ERROR: Lỗi nghiêm trọng

## 🔍 Troubleshooting

### Lỗi credentials

```
FileNotFoundError: Credentials file not found
```

**Giải pháp**: Kiểm tra đường dẫn `credentials_file` trong config.ini

### Lỗi permission

```
HttpError 403: The caller does not have permission
```

**Giải pháp**: Share Google Sheet với email của Service Account

### Download chậm

**Giải pháp**: 
- Tăng `max_workers` (5-10)
- Giảm `timeout` nếu nhiều URL timeout
- Check kết nối internet

### Rate limit

```
HttpError 429: Too Many Requests
```

**Giải pháp**: 
- Giảm `max_workers`
- Tăng `retry_delay`
- Giảm `batch_size`

## 🏗️ Cấu trúc project

```
download-image/
├── main.py                 # Entry point
├── config.ini             # Configuration
├── credentials.json       # Google credentials
├── requirements.txt       # Dependencies
├── src/
│   ├── config/
│   │   └── settings.py    # Settings loader
│   ├── domain/
│   │   └── models.py      # Domain models
│   ├── integrations/
│   │   └── google_sheets.py   # Google Sheets API
│   ├── logging/
│   │   └── logger_setup.py    # Logging config
│   ├── services/
│   │   └── download_service.py # Download logic
│   └── utils/
│       └── runtime_utils.py   # Utilities
├── output/                # Downloaded images
└── logs/                  # Log files
```

## 📄 License

MIT License - Free to use and modify

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📧 Support

Nếu gặp vấn đề, vui lòng tạo issue trên GitHub hoặc liên hệ team.

---

**Made with ❤️ by Download-Image Team**