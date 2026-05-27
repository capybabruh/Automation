from django.http import HttpResponse
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import BatchJob, ExtractionResult, RawMaterial
from .services.db_connector import MaterialLookupService
from .services.excel_generator import COLUMNS as EXCEL_COLUMNS
from .services.excel_generator import create_excel_response
from .services.ocr import run_ocr_and_extract
from .services.shelf_life import enrich_row_with_shelf_life
from .services.startup import get_startup_status, import_materials_from_excel
from .services.api_key_store import get_api_key_status, mask_api_key, save_api_key as persist_api_key


SESSION_OCR_DATA_KEY = "ocr_data"

REVIEW_FIELDS = [
    "source_doc",
    "ma_hc",
    "ten_ke_toan",
    "product_name",
    "lot_no",
    "quantity",
    "pack_quantity",
    "date_produced",
    "shelf_life",
    "company_name",
    "density",
    "ratio",
    "specific_gravity",
    "chemical_form",
    "invoice_no",
]


def _is_real_value(value):
    return value is not None and str(value).strip().lower() not in ("", "null", "none", "n/a", "-")


def _merge_rows(row_a, row_b):
    row_a = row_a or {}
    row_b = row_b or {}
    merged = {}
    all_keys = set(row_a.keys()) | set(row_b.keys())

    for key in all_keys:
        for value in (row_a.get(key), row_b.get(key)):
            if _is_real_value(value):
                merged[key] = value
                break
        if key not in merged:
            merged[key] = row_a.get(key) or row_b.get(key) or ""

    return merged


def _get_session_rows(request):
    return list(request.session.get(SESSION_OCR_DATA_KEY, []))


def _save_session_rows(request, rows):
    request.session[SESSION_OCR_DATA_KEY] = rows
    request.session.modified = True


def _apply_material_match(row, lookup_service, use_ai=False, preserve_existing=False):
    ma_hc = (row.get("ma_hc") or "").strip()
    if ma_hc:
        material = RawMaterial.objects.filter(ma_hc__iexact=ma_hc).first()
        if material:
            row["ma_hc"] = material.ma_hc
            row["ten_ke_toan"] = row.get("ten_ke_toan") or material.ten_ke_toan or ""
            row["matched_ten_nguyen_lieu"] = material.ten_nguyen_lieu
            row["match_confidence"] = row.get("match_confidence") or "ma_hc"
            row["match_score"] = row.get("match_score") or 1
            return row

    ocr_name = row.get("product_name") or row.get("ten_hc") or ""
    match = lookup_service.lookup(ocr_name, use_ai=use_ai)

    if match:
        if preserve_existing:
            row["ma_hc"] = row.get("ma_hc") or match.ma_hc
            row["ten_ke_toan"] = row.get("ten_ke_toan") or match.ten_ke_toan
        else:
            row["ma_hc"] = match.ma_hc
            row["ten_ke_toan"] = match.ten_ke_toan
        row["matched_ten_nguyen_lieu"] = match.ten_nguyen_lieu_db
        row["match_confidence"] = match.confidence
        row["match_score"] = round(float(match.score), 3)
    else:
        row.setdefault("ma_hc", "")
        row.setdefault("ten_ke_toan", "")
        row["match_confidence"] = "unmatched"
        row["match_score"] = 0

    return row


def _ocr_single_file(file_obj, errors):
    try:
        pdf_bytes = file_obj.read()
        result = run_ocr_and_extract(pdf_bytes)
        if result:
            return result[0]
    except Exception as exc:
        errors.append(f'Lỗi OCR "{file_obj.name}": {exc}')
    return None


def _persist_batch(rows, total_files):
    batch = BatchJob.objects.create(
        name=f"Batch {timezone.localtime().strftime('%Y%m%d_%H%M%S')}",
        status="completed",
        total_files=total_files,
    )

    for row in rows:
        ExtractionResult.objects.create(
            batch=batch,
            source_doc=row.get("source_doc", ""),
            ma_hc=row.get("ma_hc", ""),
            ten_hc=row.get("product_name", ""),
            ten_ke_toan=row.get("ten_ke_toan", ""),
            so_lo=row.get("lot_no", ""),
            so_luong=row.get("quantity", ""),
            so_pack=row.get("pack_quantity", ""),
            ngay_sx=row.get("date_produced", ""),
            hsd=row.get("shelf_life", ""),
            cong_ty=row.get("company_name", ""),
            ti_trong=row.get("density", ""),
            ti_le=row.get("ratio", ""),
            trong_luong_rieng=row.get("specific_gravity", ""),
            match_confidence=row.get("match_confidence", "unmatched"),
        )

    return batch


def _preview_context(rows, file_name="", warnings=None, message=None):
    return {
        "data": rows,
        "file_name": file_name,
        "so_dong": len(rows),
        "warnings": warnings or None,
        "message": message,
    }


def _update_rows_from_review_post(request):
    rows = _get_session_rows(request)
    lookup_service = MaterialLookupService()

    for idx, row in enumerate(rows):
        for field in REVIEW_FIELDS:
            key = f"rows-{idx}-{field}"
            if key in request.POST:
                row[field] = request.POST.get(key, "").strip()

        enrich_row_with_shelf_life(row)
        _apply_material_match(row, lookup_service, use_ai=False, preserve_existing=True)

    _save_session_rows(request, rows)
    return rows


def _build_excel_records(rows):
    records = []
    today_text = timezone.localtime().strftime("%d/%m/%Y")

    for idx, row in enumerate(rows, start=1):
        records.append(
            {
                EXCEL_COLUMNS[0]: idx,
                EXCEL_COLUMNS[1]: row.get("ngay_nhap") or today_text,
                EXCEL_COLUMNS[2]: row.get("ma_hc", ""),
                EXCEL_COLUMNS[3]: row.get("product_name", ""),
                EXCEL_COLUMNS[4]: row.get("ten_ke_toan", ""),
                EXCEL_COLUMNS[5]: row.get("company_name", ""),
                EXCEL_COLUMNS[6]: row.get("lot_no", ""),
                EXCEL_COLUMNS[7]: row.get("quantity", ""),
                EXCEL_COLUMNS[8]: row.get("pack_quantity", ""),
                EXCEL_COLUMNS[9]: row.get("date_produced", ""),
                EXCEL_COLUMNS[10]: row.get("shelf_life", ""),
                EXCEL_COLUMNS[11]: row.get("remaining_days", ""),
                EXCEL_COLUMNS[12]: row.get("density", ""),
                EXCEL_COLUMNS[13]: row.get("ratio", ""),
                EXCEL_COLUMNS[14]: row.get("specific_gravity", ""),
                EXCEL_COLUMNS[15]: row.get("chemical_form", ""),
                EXCEL_COLUMNS[16]: row.get("invoice_no", ""),
            }
        )

    return records


def index(request):
    context = {
        "name": "Pham Thanh Tung",
        "pending_rows": len(_get_session_rows(request)),
        "startup_status": get_startup_status(),
        "api_key_status": get_api_key_status(),
    }
    return render(request, "CoA_extract/home.html", context)


@require_POST
def initialize_materials(request):
    status = get_startup_status()
    if not status["needs_material_import"]:
        messages.info(request, f"Du lieu nguyen lieu da san sang ({status['material_count']} dong).")
        return redirect("index")

    result = import_materials_from_excel(status["excel_path"])
    if result["ok"]:
        messages.success(
            request,
            "Khoi tao du lieu thanh cong: "
            f"them {result['created']}, cap nhat {result['updated']}, bo qua {result['skipped']}.",
        )
    else:
        messages.error(request, result["error"])

    return redirect("index")


@require_POST
def save_api_key(request):
    api_key = request.POST.get("mistral_api_key", "").strip()
    try:
        saved_api_key = persist_api_key(api_key)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"Da luu API key {mask_api_key(saved_api_key)} vao database local.")

    return redirect("index")


def view_list(request):
    batches = BatchJob.objects.all().order_by("-created_at")
    return render(request, "CoA_extract/batch_list.html", {"batches": batches})


def view_ocr(request):
    if request.method != "POST":
        rows = _get_session_rows(request)
        return render(request, "CoA_extract/info_list.html", _preview_context(rows))

    coa_files = request.FILES.getlist("pdf_coa")
    sales_files = request.FILES.getlist("pdf_sales")
    use_ai_matching = request.POST.get("use_ai_matching") == "on"

    if not coa_files or not sales_files:
        return render(
            request,
            "CoA_extract/home.html",
            {
                "error": "Vui lòng chọn đầy đủ cả file CoA và file Biên bản.",
                "pending_rows": len(_get_session_rows(request)),
            },
        )

    if len(coa_files) != len(sales_files):
        return render(
            request,
            "CoA_extract/home.html",
            {
                "error": "Số lượng file CoA và Biên bản phải bằng nhau để ghép đúng từng cặp thành từng dòng.",
                "pending_rows": len(_get_session_rows(request)),
            },
        )

    for uploaded_file in coa_files + sales_files:
        if not uploaded_file.name.lower().endswith(".pdf"):
            return render(
                request,
                "CoA_extract/home.html",
                {
                    "error": f'Chỉ chấp nhận file PDF. File "{uploaded_file.name}" không hợp lệ.',
                    "pending_rows": len(_get_session_rows(request)),
                },
            )

    new_results = []
    file_names = []
    errors = []
    lookup_service = MaterialLookupService()

    for pair_no, (coa_file, sales_file) in enumerate(zip(coa_files, sales_files), start=1):
        file_names.extend([coa_file.name, sales_file.name])
        coa_data = _ocr_single_file(coa_file, errors)
        sales_data = _ocr_single_file(sales_file, errors)

        if not coa_data and not sales_data:
            continue

        merged_row = _merge_rows(coa_data, sales_data)
        merged_row["source_doc"] = "Đã ghép CoA & BB"
        merged_row["pair_no"] = pair_no
        merged_row["ngay_nhap"] = timezone.localtime().strftime("%d/%m/%Y")
        enrich_row_with_shelf_life(merged_row)
        _apply_material_match(merged_row, lookup_service, use_ai=use_ai_matching)
        new_results.append(merged_row)

    if not new_results:
        error_msg = "Không trích xuất được dữ liệu từ cặp file này."
        if errors:
            error_msg += " Chi tiết: " + "; ".join(errors)
        return render(
            request,
            "CoA_extract/home.html",
            {"error": error_msg, "pending_rows": len(_get_session_rows(request))},
        )

    _persist_batch(new_results, total_files=len(coa_files) + len(sales_files))

    all_results = _get_session_rows(request) + new_results
    _save_session_rows(request, all_results)

    context = _preview_context(
        all_results,
        file_name=", ".join(file_names),
        warnings=errors,
        message=f"Đã thêm {len(new_results)} dòng mới. Tổng file Excel hiện có {len(all_results)} dòng.",
    )
    return render(request, "CoA_extract/info_list.html", context)


@require_POST
def review_ocr_data(request):
    rows = _update_rows_from_review_post(request)
    context = _preview_context(rows, message="Đã lưu chỉnh sửa và chạy lại matching nội bộ.")
    return render(request, "CoA_extract/info_list.html", context)


@require_POST
def clear_ocr_data(request):
    request.session.pop(SESSION_OCR_DATA_KEY, None)
    request.session.modified = True
    return redirect("index")


def export_excel(request):
    if request.method == "POST":
        ocr_data = _update_rows_from_review_post(request)
    else:
        ocr_data = _get_session_rows(request)

    if not ocr_data:
        return HttpResponse("Không có dữ liệu để xuất", status=400)

    records = _build_excel_records(ocr_data)
    return create_excel_response(records)
