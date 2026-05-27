# Hệ thống trích xuất CoA và Biên bản

Ứng dụng Django dùng Mistral OCR để đọc PDF CoA và Biên bản, ghép từng cặp tài liệu thành từng dòng dữ liệu, cho kiểm tra thủ công trước khi xuất file Excel.

## Tính năng chính

| Tính năng | Trạng thái | Mô tả |
|---|---|---|
| Upload theo cặp | Đã có | Upload `CoA + Biên bản`; mỗi cặp tạo 1 dòng kết quả |
| Append nhiều lần | Đã có | Upload cặp mới để bổ sung dòng mới vào file Excel tạm trong session |
| OCR PDF | Đã có | `CoA_extract/services/ocr.py` gọi Mistral OCR |
| Ghép dữ liệu | Đã có | Merge CoA và Biên bản, ưu tiên giá trị không rỗng |
| Tính HSD còn lại | Đã có | Parse ngày/duration bằng `shelf_life.py` |
| Matching nguyên liệu | Đã có | Tra `RawMaterial` bằng exact, normalize, alias, fuzzy, optional AI |
| Review trước export | Đã có | Bảng editable trong `info_list.html` |
| Xuất Excel | Đã có | `excel_generator.py` tạo `.xlsx` bằng openpyxl |
| Lịch sử batch | Đã có | Lưu `BatchJob` và `ExtractionResult` vào SQLite |
| Bản chạy Windows | Đã có | Đóng gói thành GitHub Release asset cho người dùng Windows |

## Luồng sử dụng

1. Mở trang chủ.
2. Upload cùng số lượng file CoA và Biên bản.
3. Hệ thống ghép `CoA[1] + Biên bản[1]`, `CoA[2] + Biên bản[2]`, ...
4. Mỗi cặp tạo 1 dòng và append vào bảng kiểm tra.
5. Người dùng sửa lại các ô nếu OCR/matching chưa đúng.
6. Bấm `Lưu kiểm tra` để cập nhật lại session và matching nội bộ.
7. Bấm `Xuất file Excel (.xlsx)` để tải file đầu ra.
8. Có thể quay lại upload thêm cặp mới trước khi export.

## File Excel nguyên liệu đầu vào

File đang dùng: `pif_raw_materials_final.xlsx`

[FACT] Cấu trúc file hiện tại:

| Cột | Header | Ý nghĩa | Dùng trong import |
|---|---|---|---|
| A | `Mã HC` | Mã hóa chất/nguyên liệu, khóa unique | Có, map vào `RawMaterial.ma_hc` |
| B | `Tên nguyên liệu` | Tên nguyên liệu dùng để matching OCR | Có, map vào `RawMaterial.ten_nguyen_lieu` |
| C | `Tên kế toán` | Tên xuất ra cột kế toán trong file kết quả | Có, map vào `RawMaterial.ten_ke_toan` |
| D | `Chức năng` | Mô tả chức năng nguyên liệu | Chưa dùng trong model hiện tại |

[FACT] File có `A1:D251`, gồm 1 dòng header và 250 dòng dữ liệu.

Ví dụ:

| Mã HC | Tên nguyên liệu | Tên kế toán | Chức năng |
|---|---|---|---|
| HC077 | Euperlan PCO GEN | Euperlan PCO - Kg/ OPULYN 301 | Làm đục nền |
| HC152 | Jojoba aqua 120 | JOJOBA AQUA 120 | Làm mượt tóc và da |
| HC138 | Emylsifying wax | Emulsifying wax | Sáp tạo đặc |

Import vào database:

```powershell
python manage.py import_materials --file "D:\LuckyProject\Automation\pif_raw_materials_final.xlsx"
```

Lưu ý: command `import_materials` hiện đọc 3 cột đầu tiên. Cột `Chức năng` chưa được lưu vì model `RawMaterial` chưa có field tương ứng.

## File Excel đầu ra

Service xuất Excel nằm ở `CoA_extract/services/excel_generator.py`.

Các cột đầu ra:

```text
STT
Ngày nhập
Mã HC
Tên NL
Tên NL (kế toán)
Tên Công ty
Số lô
Số lượng (kg)
Số pack về
Ngày SX
HSD
HSD còn lại
Tỉ trọng
Tỉ lệ
Trọng lượng riêng
Hình dạng hóa chất
Số hóa đơn/biên bản
```

Nếu người dùng nhập/sửa `Mã HC` trong bảng review, hệ thống sẽ tra lại `RawMaterial` để tự điền `Tên NL (kế toán)` trước khi export.

## Tải và chạy bản Windows từ GitHub Release

Vào tab **Releases** của repository, tải file ZIP bản phát hành, ví dụ:

```text
MaterialOCR-windows.zip
```

Giải nén ZIP, sau đó chạy:

```text
MaterialOCR/MaterialOCR.exe
```

Khi chạy, ứng dụng mở server local tại:

```text
http://127.0.0.1:8000/
```

Tạo file `.env` cùng thư mục với `MaterialOCR.exe`:

```text
MaterialOCR/
├── MaterialOCR.exe
├── .env
└── _internal/
```

Nội dung `.env` tối thiểu:

```env
MISTRAL_API_KEY=your-mistral-api-key
```

[FACT] `.env` không được đóng gói vào `.exe`, không được đưa lên GitHub Release và không được commit lên Git.

### Database trong bản `.exe`

- Bản release không ship file `db.sqlite3`, `.env`, log runtime, file Excel mẫu hoặc `_internal/db_template.sqlite3` dạng file rời.
- Template database sạch được nhúng trong code và chỉ được bung ra thành `MaterialOCR/db.sqlite3` ở máy người dùng trong lần chạy đầu.
- `MaterialOCR/db.sqlite3` là runtime database của từng máy, chứa API key local, batch/kết quả phát sinh khi sử dụng.
- Không đưa `MaterialOCR/db.sqlite3` vào GitHub Release, vì đó là dữ liệu runtime của máy build/test hoặc của người dùng.

Nếu muốn reset dữ liệu runtime của bản `.exe`, tắt app rồi xóa:

```text
MaterialOCR/db.sqlite3
```

Lần chạy tiếp theo app sẽ tự tạo lại database runtime mới từ template nhúng.

## Build và tạo GitHub Release asset

Yêu cầu:

- Python 3.10+
- PyInstaller
- Dependencies trong `requirements.txt`

Build dev:

```powershell
pyinstaller MaterialOCR.spec --noconfirm
```

Output:

```text
dist/MaterialOCR/MaterialOCR.exe
```

Tạo ZIP sạch để upload lên GitHub Release:

```powershell
.\scripts\build_release.ps1
```

Upload `MaterialOCR-windows.zip` vào phần **Assets** của GitHub Release.

Script release sẽ tự fail nếu package còn chứa các file sau:

```text
.env
db.sqlite3
db_template.sqlite3
pif_raw_materials_final.xlsx
*.xlsx
*.log
logs/
```

Các file/thư mục `build/`, `dist/`, `dist_release/`, `db.sqlite3`, `.env`, `MaterialOCR-windows.zip`, `__pycache__/` đã được ignore khỏi Git.

## Cài đặt để phát triển

Yêu cầu:

- Python 3.10+
- SQLite
- Mistral API key

Tạo môi trường:

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

Tạo `.env`:

```powershell
New-Item .env -ItemType File
```

Điền tối thiểu:

```env
MISTRAL_API_KEY=your-mistral-api-key
```

Tạo database:

```powershell
python manage.py migrate
```

Import danh sách nguyên liệu:

```powershell
python manage.py import_materials --file "D:\LuckyProject\Automation\pif_raw_materials_final.xlsx"
```

Chạy server:

```powershell
python manage.py runserver
```

Truy cập:

```text
http://127.0.0.1:8000/
```

Hoặc chạy nhanh trên Windows:

```powershell
.\run_server.bat
```

## Cấu trúc codebase

```text
Automation/
├── manage.py
├── requirements.txt
├── run_app.py
├── MaterialOCR.spec
├── db_template.sqlite3
├── pif_raw_materials_final.xlsx
├── run_server.bat
├── processing_app/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
└── CoA_extract/
    ├── models.py
    ├── views.py
    ├── urls.py
    ├── admin.py
    ├── services/
    │   ├── ocr.py
    │   ├── db_connector.py
    │   ├── excel_generator.py
    │   └── shelf_life.py
    ├── management/
    │   └── commands/
    │       └── import_materials.py
    ├── migrations/
    └── templates/
        └── CoA_extract/
            ├── base.html
            ├── home.html
            ├── info_list.html
            └── batch_list.html
```

## Model chính

| Model | Vai trò |
|---|---|
| `RawMaterial` | Master data nguyên liệu: `ma_hc`, `ten_nguyen_lieu`, `ten_ke_toan` |
| `MaterialAlias` | Alias OCR đã match với mã nguyên liệu |
| `BatchJob` | Lịch sử một lần xử lý upload |
| `ExtractionResult` | Dòng kết quả đã trích xuất và lưu theo batch |
| `CoAModel` | Model cũ cho dữ liệu CoA |

## Lưu ý vận hành

- `db.sqlite3` là runtime database, đã được ignore trong git.
- `db_template.sqlite3` là template nguồn trong repo; bản release dùng template nhúng và không ship file này dạng rời.
- `build/`, `dist/` và `dist_release/` là artifact đóng gói, đã được ignore trong git.
- `__pycache__` và bytecode Python đã được ignore ở mọi thư mục con.
- OCR đang chạy đồng bộ trong request, nên file lớn hoặc nhiều cặp có thể chậm.
- AI matching là tùy chọn; mặc định hệ thống ưu tiên matching nội bộ để giảm chi phí API.
- Không commit `.env`, API key, database runtime hoặc output export.

## Tech stack

Django 5, SQLite, Mistral AI, openpyxl, python-dateutil, PyInstaller.
