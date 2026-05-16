# 📋 Implementation Plan v4 — Hệ thống Nhập liệu NL Tự động (Django + Mistral Large 3 Single-call)

> **Mode: `[Architecture]`** | Agent.md P0→P2 stack | Mistral Large 3 xử lý OCR + JSON extraction trong 1 API call/file, Django thay Streamlit
> **Dự án mới hoàn toàn** — kế thừa bài học từ `testOCR` + plan v3

---

## 🔒 P0 — Safety & Escalation Checklist

| Hạng mục | Trạng thái | Ghi chú |
|----------|-----------|---------|
| API credentials | `[FACT]` Mistral dùng API key (1 biến) | `.env` + `django-environ` hoặc `python-dotenv` |
| DB engine | `[FACT]` SQLite 3 (Django built-in) | `db.sqlite3`, không cần DB credentials |
| Schema migration | 🔴 **Escalation required** | `makemigrations` / `migrate` trước khi tạo bảng mới |
| Alias table | 🔴 **Escalation required** | `material_aliases` là schema mới |
| PII/Synthetic data | `[FACT]` dữ liệu NL, không dùng PII cá nhân | OK |

> [!CAUTION]
> **Escalation Policy**: mọi thay đổi schema Django ORM như `CreateModel`, `AddField` cho alias/batch/log tables cần user xác nhận trước khi triển khai thật.

---

## 🎯 Mục tiêu & State Map

```
[FACT] Hiện có:
├── SQLite 3 (Django built-in) → db.sqlite3 → raw_materials (255 records)
├── normalize_name() + keyword_overlap_score() → proven 255 records
├── CSV/XLSX reference files
└── Bài học từ testOCR: multi-batch, 5-step matching, .exe launcher

[TARGET] Cần xây:
├── Django Web App: upload PDF → OCR → match → preview → export
├── OCR Pipeline: PDF → Mistral Large 3 Document QnA → JSON (1 API call/file)
├── DB Lookup: 5-step matching (Exact→Normalize→Alias→Fuzzy→AI)
├── Excel Export: openpyxl + conditional formatting (HSD < 90d = đỏ)
├── Async Jobs: Celery/Redis cho batch xử lý nặng
└── Multi-batch UI: lịch sử batch + kết quả lưu DB, không phụ thuộc session_state
```

---

## 🏗️ Kiến trúc (Diff vs plan v3)

```diff
  # Cải tiến từ v3 (Streamlit) → v4 (Django):

- UI: Streamlit single-process app
+ UI: Django templates + Bootstrap/HTMX + admin dashboard

- State: `session_state.all_records`
+ State: Django ORM (`Batch`, `DocumentUpload`, `ExtractionResult`, `MatchResult`)

- Processing: sync request/response
+ Processing: Celery worker + Redis queue cho OCR/matching/export

- Entry point: `app.py`
+ Entry point: `manage.py`, `config/settings.py`, `urls.py`

- Launcher: `setup_project.py` → `.exe`
+ Launcher: `bootstrap.py` / `docker compose up` / `manage.py` commands

- Multi-batch: in-memory tích lũy
+ Multi-batch: DB-backed batch history, có filter, resume, retry

- Frontend: Streamlit table preview
+ Frontend: server-rendered preview + download endpoint + admin ops
```

### Cấu trúc thư mục

```
project/
├── manage.py
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── common/
│   │   ├── utils.py
│   │   └── validators.py
│   ├── documents/
│   │   ├── models.py
│   │   ├── views.py
│   │   ├── forms.py
│   │   ├── services/
│   │   │   ├── ocr_extractor.py
│   │   │   └── file_parser.py
│   │   └── templates/documents/
│   ├── materials/
│   │   ├── models.py
│   │   ├── services/
│   │   │   ├── db_connector.py
│   │   │   └── matching.py
│   │   └── admin.py
│   ├── exports/
│   │   ├── services/excel_generator.py
│   │   └── views.py
│   └── dashboard/
│       ├── views.py
│       └── templates/dashboard/
├── templates/
├── static/
├── media/
├── tasks/
│   ├── celery.py
│   └── jobs.py
├── data/
├── outputs/
├── docker-compose.yml
├── requirements.txt
├── .env
└── .env.example
```

---

## 📊 Output Contract (.xlsx)

| Cột | Nguồn | Ghi chú |
|-----|-------|---------|
| STT | Auto | — |
| Ngày nhập | `timezone.now()` | — |
| Mã HC | DB lookup (5-step) | — |
| Tên NL | OCR (CoA) | — |
| Tên NL (kế toán) | DB lookup | — |
| **Tên Công ty** | OCR (CoA) | **`[NEW]`** tên nhà sản xuất/nhà cung cấp |
| Số lô | OCR (CoA) | — |
| Số lượng (kg) | OCR (Delivery) | — |
| Số pack về | OCR (Delivery) | — |
| Ngày SX | OCR (CoA) | — |
| HSD | OCR (CoA) | **Đỏ nếu < 90d** |
| HSD còn lại | Calc | **Đỏ nếu < 90d** |
| **Tỉ trọng** | OCR (CoA) | **`[NEW]`** Density (g/cm³) |
| **Tỉ lệ** | OCR (CoA) | **`[NEW]`** Purity/Concentration (%) |
| **Trọng lượng riêng** | OCR (CoA) | **`[NEW]`** Specific gravity |
| **Hình dạng hóa chất** | OCR (CoA) | **`[NEW]`** Dạng vật lý |
| **Số hóa đơn/biên bản** | OCR (Invoice/Delivery) | **`[NEW]`** nếu có |

---

## 📦 Phase 1 — Config & Infrastructure `[~20 min]`

### Task 1.1: `settings.py` — Django config `[P0 Safety]`

```python
from pathlib import Path
import os
import environ

BASE_DIR = Path(__file__).resolve().parent.parent
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

MISTRAL_API_KEY = env("MISTRAL_API_KEY", default="")
MISTRAL_EXTRACT_MODEL = env("MISTRAL_EXTRACT_MODEL", default="mistral-large-2512")
MISTRAL_MATCH_MODEL = env("MISTRAL_MATCH_MODEL", default="mistral-large-2512")
FUZZY_THRESHOLD = env.float("FUZZY_THRESHOLD", default=0.4)
EXPIRY_WARNING_DAYS = env.int("EXPIRY_WARNING_DAYS", default=90)

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
STATIC_URL = "/static/"
```

### Task 1.2: `.env.example`
```env
DEBUG=false
SECRET_KEY=replace-me
ALLOWED_HOSTS=localhost,127.0.0.1
MISTRAL_API_KEY=your-mistral-api-key
MISTRAL_EXTRACT_MODEL=mistral-large-2512
MISTRAL_MATCH_MODEL=mistral-large-2512
FUZZY_THRESHOLD=0.4
EXPIRY_WARNING_DAYS=90s
REDIS_URL=redis://localhost:6379/0
```

### Task 1.3: `requirements.txt`
```
Django>=5.0
django-environ>=0.11.0
mistralai>=1.0.0
openpyxl>=3.1.0
celery>=5.3.0
redis>=5.0.0
pandas>=2.0.0
whitenoise>=6.6.0
```

### Task 1.4: Core contracts `[P1 Fact]`

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class CoARecord:
    ten_nguyen_lieu: str
    so_lo: str
    ngay_san_xuat: Optional[datetime] = None
    han_su_dung: Optional[datetime] = None
    ten_cong_ty: Optional[str] = None
    ti_trong: Optional[str] = None
    ti_le: Optional[str] = None
    trong_luong_rieng: Optional[str] = None
    hinh_dang_hoa_chat: Optional[str] = None

@dataclass
class DeliveryRecord:
    ten_nguyen_lieu: str
    so_luong_kg: Optional[float] = None
    so_pack: Optional[int] = None
    so_hoa_don: Optional[str] = None

@dataclass
class MaterialMatch:
    ma_hc: str
    ten_nguyen_lieu_db: str
    ten_ke_toan: str
    confidence: str
    score: float = 1.0

@dataclass
class OutputRecord:
    stt: int
    ngay_nhap: datetime
    ma_hc: str
    ten_nl: str
    ten_ke_toan: str
    ten_cong_ty: Optional[str] = None
    so_lo: str = ""
    so_luong_kg: Optional[float] = None
    so_pack: Optional[int] = None
    ngay_sx: Optional[datetime] = None
    hsd: Optional[datetime] = None
    thoi_gian_hsd_con_lai: Optional[int] = None
    ti_trong: Optional[str] = None
    ti_le: Optional[str] = None
    trong_luong_rieng: Optional[str] = None
    hinh_dang_hoa_chat: Optional[str] = None
    so_hoa_don: Optional[str] = None
```

### Task 1.5: Kiểm tra hạ tầng
- [ ] SQLite file created after `python manage.py migrate`
- [ ] Redis running for Celery
- [ ] Mistral API key hoạt động
- [ ] `python manage.py migrate`

---

## 📦 Phase 2 — OCR + Extraction (Mistral Large 3 single-call) `[~25 min]`

### Task 2.1: `ocr_extractor.py` — service layer `[P2 Cost]`

**Tư duy kiến trúc**: Django tách request, service, task rõ ràng; OCR và JSON extraction gộp vào **1 lần gọi `client.chat.complete()`** bằng Document QnA của `mistral-large-2512`. Large 3 tự đọc PDF, hiểu layout, rồi trả JSON mode; bỏ bước OCR Markdown trung gian để giảm latency + API call cost.

```python
import base64
import json
from mistralai import Mistral

from django.conf import settings

COA_SYSTEM_PROMPT = """You are a document data extractor. Extract raw material info from this CoA document.
Return ONLY valid JSON object with key \"items\" containing an array:
{"items": [{
  "ten_nguyen_lieu":"...",
  "so_lo":"...",
  "ngay_san_xuat":"DD/MM/YYYY or null",
  "han_su_dung":"DD/MM/YYYY or null",
  "ten_cong_ty":"... or null",
  "ti_trong":"... or null",
  "ti_le":"... or null",
  "trong_luong_rieng":"... or null",
  "hinh_dang_hoa_chat":"... or null"
}]}
Rules: dates→DD/MM/YYYY. Missing→null."""

def get_client() -> Mistral:
    return Mistral(api_key=settings.MISTRAL_API_KEY)

def extract_pdf_to_json(client: Mistral, pdf_bytes: bytes, system_prompt: str) -> list[dict]:
    """Single API call: PDF bytes → OCR internally → structured JSON."""
    pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
    response = client.chat.complete(
        model=settings.MISTRAL_EXTRACT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "OCR this PDF internally and extract the requested fields as JSON.",
                    },
                    {
                        "type": "document_url",
                        "document_url": f"data:application/pdf;base64,{pdf_b64}",
                    },
                ],
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
        max_tokens=4096,
    )
    result = json.loads(response.choices[0].message.content)
    items = result.get("items", [])
    return items if isinstance(items, list) else [items]
```

### Task 2.2: Multi-page handling
- [ ] Large 3 đọc multi-page PDF trực tiếp qua `document_url`
- [ ] Log file size + input/output token cost per batch
- [ ] Nếu PDF quá lớn/context overflow: split theo file/page range ở fallback path

### Task 2.3: Date normalization
- [ ] Regex parser hỗ trợ 5+ format từ testOCR
- [ ] Fallback `None` + form nhập tay trong Django admin/UI

### Task 2.4: Async jobs
- [ ] Single-call extraction chạy bằng Celery task
- [ ] Trả `job_id` cho UI để poll status

### Task 2.5: Cost guard `[P2]`
- [ ] Assert mỗi PDF chỉ gọi `client.chat.complete()` đúng 1 lần trong extraction path
- [ ] Cache key: `sha256(pdf_bytes + system_prompt + MISTRAL_EXTRACT_MODEL)`
- [ ] Log metrics: `api_calls=1`, `input_tokens`, `output_tokens`, `model`, `duration_ms`
- [ ] Không gọi `client.ocr.process()` trong happy path; chỉ dùng làm fallback khi user bật flag `USE_OCR_FALLBACK=true`

---

## 📦 Phase 3 — Database Integration `[~45 min]`

### Task 3.1: `db_connector.py` — Django ORM + cache + 5-step

```python
from typing import Optional
from django.core.cache import cache

from config import FUZZY_THRESHOLD
from apps.materials.models import RawMaterial, MaterialAlias
from apps.materials.schemas import MaterialMatch

def normalize_name(name: str) -> str:
    """[FACT] Proven với 255 records — viết thường, bỏ ký tự đặc biệt, giữ tiếng Việt."""
    ...

def keyword_overlap_score(name_a: str, name_b: str) -> float:
    """[FACT] Đếm từ > 2 ký tự, ưu tiên token thương mại/hoá chất."""
    ...

class MaterialLookupService:
    def __init__(self):
        self._cache_key = "materials:all"

    def load_cache(self):
        ...

    def lookup(self, ocr_name: str, use_ai: bool = True) -> Optional[MaterialMatch]:
        """5-step matching: Exact → Normalize → Alias → Fuzzy → AI."""
        ...

    def save_alias(self, ocr_name: str, ma_hc: str, ten_nl: str, confidence: str = "manual"):
        ...
```

### Task 3.2: Matching Pipeline (5 bước)

```mermaid
graph TD
    A["OCR name"] --> B{"1. Exact match?<br/>(cache)"}
    B -->|Yes| Z["Return MaterialMatch"]
    B -->|No| C{"2. Normalized?<br/>(normalize_name)"}
    C -->|Yes| Z
    C -->|No| D{"3. Alias table?<br/>(cache)"}
    D -->|Yes| Z
    D -->|No| E{"4. Keyword overlap?<br/>(score > 0.4)"}
    E -->|Yes| F["Return match + fuzzy flag"]
    E -->|No| G{"5. AI matching?<br/>(Mistral Chat)"}
    G -->|conf >= 0.6| H["Return match + auto-save alias"]
    G -->|No match| I["Manual review in UI"]
    I -->|User confirms| J["save_alias()"]
    J --> Z
```

> [!IMPORTANT]
> **Cải tiến v4**: matching vẫn giữ 5-step của v3, nhưng layer thực thi đổi sang Django ORM + cache + task queue.

### Task 3.3: Alias Table Schema `[P0 — Cần Escalation]`

```python
class MaterialAlias(models.Model):
    ocr_name = models.CharField(max_length=500, unique=True)
    matched_ma_hc = models.CharField(max_length=50)
    matched_ten_nl = models.CharField(max_length=500, blank=True, null=True)
    confidence = models.CharField(max_length=20, default="manual")
    created_at = models.DateTimeField(auto_now_add=True)
```

> [!CAUTION]
> Đây là schema migration. Chỉ ghi trong plan, chưa chạy `migrate` khi chưa có xác nhận.

---

## 📦 Phase 4 — Excel Generation `[~30 min]`

*(Giữ nguyên logic từ v3, tách thành export service của Django)*

### Task 4.1: `excel_generator.py`
- [ ] Header: bold, `HEADER_FILL (#4472C4)`, freeze row 1
- [ ] HSD < 90d → `RED_FILL` + `WHITE_FONT`
- [ ] Column widths cập nhật theo v3.1
- [ ] Sheet name: `"Nhập NL {DD-MM-YYYY}"`
- [ ] Nhóm cột mới có header color riêng: `LIGHT_PURPLE_FILL (#B4A7D6)`
- [ ] Export trả file qua Django `FileResponse`

### Task 4.2: Export endpoint
- [ ] Tạo `GET /exports/batches/<id>/xlsx/`
- [ ] Cho phép tải lại lịch sử batch đã xử lý

---

## 📦 Phase 5 — Django UI + Batch Flow `[~60 min]`

### Task 5.1: Web flow

```mermaid
graph TD
    A["🏠 Django Home"] --> CHK{"DB connected?"}
    CHK -->|No| ERR["❌ Lỗi + hướng dẫn Docker/Redis"]
    CHK -->|Yes| DASH["📦 Dashboard + stats"]
    DASH --> UP1["📤 Upload CoA (PDF)"]
    DASH --> UP2["📤 Upload Delivery (PDF)"]
    UP1 --> V{"Cả 2 uploaded?"}
    UP2 --> V
    V -->|No| W["⚠️ Chờ đủ file"]
    V -->|Yes| Q["⚡ Create Celery Job"]
    Q --> OCR["Mistral Large 3 single-call OCR+JSON"]
    OCR --> DB["DB Lookup 5-step"]
    DB --> PRE["Preview table + manual fix"]
    PRE --> EXP["📥 Download .xlsx"]
```

### Task 5.2: UI Components
- [ ] Django form upload cho CoA/Delivery PDF
- [ ] Batch history page: lọc theo status, thời gian, user session
- [ ] Preview table server-rendered, dùng màu theo confidence
- [ ] Manual review form cho unmatched rows
- [ ] Toggle AI matching trong UI
- [ ] Metrics: tổng NL, matched, AI matched, unmatched, HSD cảnh báo

### Task 5.3: Admin & ops
- [ ] Django admin quản lý `RawMaterial`, `MaterialAlias`, `BatchJob`
- [ ] Action “re-run matching” cho batch cũ
- [ ] Health page kiểm tra DB, Redis, Mistral config

### Task 5.4: UX stack khuyến nghị
- [ ] Django templates + Bootstrap 5
- [ ] HTMX cho upload/polling nhẹ
- [ ] Nếu cần realtime sâu hơn thì cân nhắc Django Channels ở phase sau

---

## 📦 Phase 6 — Dev/Deploy Bootstrap `[~25 min]`

### Task 6.1: `docker-compose.yml`
- [ ] Services: `web`, `worker`, `redis`
- [ ] `web` chạy `gunicorn`
- [ ] `worker` chạy `celery -A config worker`
- [ ] Volume cho `media/outputs/` để giữ file export

### Task 6.2: Bootstrap script
- [ ] `bootstrap.py` hoặc `scripts/start_dev.py`
- [ ] Tạo `.env` từ `.env.example` nếu thiếu
- [ ] Chạy `migrate`, `collectstatic`, `createsuperuser` gợi ý
- [ ] Mở browser sau khi web service sẵn sàng

### Task 6.3: Non-functional
- [ ] Logging chuẩn hóa cho OCR/job/matching/export
- [ ] Retry policy cho Mistral API
- [ ] Timeout guard cho file lớn

---

## ⚠️ Rủi ro & Khắc phục (P0 format)

| # | Rủi ro | Mức | Status | Giải pháp | Khắc phục |
|---|--------|-----|--------|-----------|-----------|
| R1 | OCR sai tên NL | 🟡 | `[ASSUMPTION]` Large 3 Document QnA đủ tốt cho CoA/Delivery | User review + 5-step matching | AI auto-learn alias |
| R2 | Date format lạ | 🟡 | `[FACT]` regex 5+ format đã proven | Multi-format parser | Fallback user nhập tay |
| R3 | Tên NL không match DB | 🟡 | `[FACT]` 5-step + AI matching giải quyết phần lớn | Pipeline + alias auto-learn | Manual dropdown/UI fix |
| R4 | Django request timeout | 🟡 | `[FACT]` OCR nặng nên không chạy sync | Celery worker + polling | Retry/resume job |
| R5 | Mistral API downtime | 🟡 | `[UNKNOWN]` | Retry logic + user notification | Fallback manual input |
| R6 | Redis down | 🟢 | `[FACT]` health check khả thi | Startup validation | Hướng dẫn UI |
| R7 | File upload quá lớn | 🟢 | `[ESTIMATE]` PDF CoA/Delivery thường nhỏ | Limit size + warning | Chunk/reject |
| R8 | JSON mode trả object không array | 🟢 | `[FACT]` JSON mode cần root object | Prompt dùng `{"items":[...]}` wrapper | Parse `.get("items")` |
| R9 | Chi phí Large 3 cao hơn small | 🟡 | `[FACT]` `mistral-large-2512` dùng cho OCR+JSON single-call | Giảm 2 calls/file → 1 call/file, log token/job, cache kết quả | Cho phép override `MISTRAL_EXTRACT_MODEL` trong `.env` |
| R10 | Single-call JSON thiếu chi tiết layout | 🟡 | `[ASSUMPTION]` ít xảy ra với PDF chuẩn | Confidence score + manual review | Fallback tách page hoặc OCR processor nếu batch lỗi nhiều |

---

## 📅 Thứ tự triển khai

| Phase | Task | Thời gian | Phụ thuộc | Diff vs v3 |
|-------|------|-----------|-----------|------------|
| **1** | Config + Django project + Infra | ~20 min | — | Streamlit → Django |
| **2** | OCR+Extraction (single-call) | ~25 min | Phase 1 | Giảm 2 API calls/file → 1 API call/file |
| **3** | DB Integration + 5-step | ~45 min | Phase 1 | ORM + cache + alias model |
| **4** | Excel Generation | ~30 min | Phase 2,3 | Không đổi |
| **5** | Django UI + Batch Flow | ~60 min | Phase 2-4 | **Web UI + history + admin** |
| **6** | Dev/Deploy Bootstrap | ~25 min | Phase 5 | **web/worker/redis/db** |

**Tổng: ~3.25-3.75 giờ**

---

## 🔧 Tech Stack

| Component | Technology | Ghi chú |
|-----------|-----------|---------|
| Web Framework | Django 5 | `[NEW]` thay Streamlit |
| OCR + JSON Extraction | Mistral Large 3 (`mistral-large-2512`) | `[P2]` 1 API call/file qua Document QnA + JSON mode |
| AI Matching | Mistral Large 3 (`mistral-large-2512`) | `[NEW]` Step 5 semantic matching |
| Database | SQLite 3 (Django built-in) | — |
| Queue | Celery + Redis | `[NEW]` xử lý batch async |
| Excel | `openpyxl` | — |
| ORM | Django ORM | — |
| Config | `django-environ` / `python-dotenv` | `[P0]` secrets tách riêng |
| UI | Django Templates + Bootstrap 5 + HTMX | `[NEW]` server-rendered |
| Export | `FileResponse` | — |
| Static serving | `whitenoise` | deploy đơn giản |

---

## 🔑 Tóm tắt cải tiến (v3 → v4)

| Hạng mục | v3 (Mistral + Streamlit) | v4 (Mistral + Django) | Lý do |
|----------|--------------------------|------------------------|-------|
| UI | Streamlit | Django templates + HTMX | Web app chuẩn, control tốt hơn |
| State | session_state | DB-backed batch/job models | Bền hơn, audit được |
| Processing | sync app | Celery async | Tránh timeout |
| Admin | Không có | Django admin | Vận hành dễ |
| Export | download trực tiếp | download endpoint + history | Tái sử dụng tốt hơn |
| Bootstrap | `.exe` launcher | `bootstrap script` + optional Redis service | Hợp với web stack |
| AI/OCR | Mistral giữ nguyên | Large 3 single-call OCR+JSON | Giảm API calls/cost, vẫn giữ JSON mode |

> [!NOTE]
> Plan v4 kế thừa toàn bộ **P0→P2 priority stack** từ Agent.md và giữ nguyên bài học testOCR, nhưng thay lớp giao diện/trạng thái sang Django để phù hợp dự án web bền vững hơn.
