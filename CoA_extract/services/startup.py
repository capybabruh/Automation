import os
import sys

from django.conf import settings
from django.db.utils import OperationalError
from openpyxl import load_workbook

from CoA_extract.models import RawMaterial


MASTER_EXCEL_NAME = "pif_raw_materials_final.xlsx"


def get_resource_path(filename):
    candidates = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(os.path.join(sys._MEIPASS, filename))
    candidates.append(os.path.join(str(settings.BASE_DIR), filename))

    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[-1]


def get_startup_status():
    db_path = str(settings.DATABASES["default"]["NAME"])
    excel_path = get_resource_path(MASTER_EXCEL_NAME)
    db_error = ""

    try:
        material_count = RawMaterial.objects.count()
    except OperationalError as exc:
        material_count = 0
        db_error = str(exc)

    return {
        "is_frozen": bool(getattr(sys, "frozen", False)),
        "db_path": db_path,
        "db_exists": os.path.exists(db_path),
        "excel_path": excel_path,
        "excel_exists": os.path.exists(excel_path),
        "material_count": material_count,
        "needs_material_import": material_count == 0,
        "db_error": db_error,
    }


def import_materials_from_excel(file_path=None):
    file_path = file_path or get_resource_path(MASTER_EXCEL_NAME)
    if not os.path.exists(file_path):
        return {
            "ok": False,
            "created": 0,
            "updated": 0,
            "skipped": 0,
            "error": f"Khong tim thay file Excel: {file_path}",
        }

    workbook = load_workbook(file_path, read_only=True, data_only=True)
    worksheet = workbook.active
    rows = worksheet.iter_rows(values_only=True)
    header = next(rows, None)

    if not header or len(header) < 2:
        return {
            "ok": False,
            "created": 0,
            "updated": 0,
            "skipped": 0,
            "error": "File Excel phai co it nhat 2 cot: Ma HC, Ten nguyen lieu.",
        }

    count_created = 0
    count_updated = 0
    count_skipped = 0

    for row in rows:
        ma_hc = "" if row[0] is None else str(row[0]).strip()
        ten_nl = "" if row[1] is None else str(row[1]).strip()
        ten_ke_toan = "" if len(row) <= 2 or row[2] is None else str(row[2]).strip()

        if not ma_hc or not ten_nl or ma_hc.lower() == "nan" or ten_nl.lower() == "nan":
            count_skipped += 1
            continue

        _, created = RawMaterial.objects.update_or_create(
            ma_hc=ma_hc,
            defaults={
                "ten_nguyen_lieu": ten_nl,
                "ten_ke_toan": ten_ke_toan,
            },
        )

        if created:
            count_created += 1
        else:
            count_updated += 1

    return {
        "ok": True,
        "created": count_created,
        "updated": count_updated,
        "skipped": count_skipped,
        "error": "",
    }
