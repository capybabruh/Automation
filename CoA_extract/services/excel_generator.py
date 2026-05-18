import io
from datetime import datetime
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows
from django.utils import timezone
from django.http import FileResponse

# Output columns as defined in OutputContract
COLUMNS = [
    "STT",
    "Ngày nhập",
    "Mã HC",
    "Tên NL",
    "Tên NL (kế toán)",
    "Tên Công ty",
    "Số lô",
    "Số lượng (kg)",
    "Số pack về",
    "Ngày SX",
    "HSD",
    "HSD còn lại",
    "Tỉ trọng",
    "Tỉ lệ",
    "Trọng lượng riêng",
    "Hình dạng hóa chất",
    "Số hóa đơn/biên bản"
]

def generate_excel(records: list[dict]) -> io.BytesIO:
    """
    Generate an Excel file from a list of output records.
    """
    df = pd.DataFrame(records, columns=COLUMNS)
    
    wb = openpyxl.Workbook()
    ws = wb.active
    current_date_str = timezone.now().strftime("%d-%m-%Y")
    ws.title = f"Nhập NL {current_date_str}"

    for r in dataframe_to_rows(df, index=False, header=True):
        ws.append(r)

    # Styles
    HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    NEW_COL_HEADER_FILL = PatternFill(start_color="B4A7D6", end_color="B4A7D6", fill_type="solid")
    RED_FILL = PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid")
    WHITE_FONT = Font(color="FFFFFF", bold=True)
    BOLD_FONT = Font(bold=True, color="FFFFFF")
    THIN_BORDER = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    
    new_columns = [
        "Tên Công ty", "Tỉ trọng", "Tỉ lệ", 
        "Trọng lượng riêng", "Hình dạng hóa chất", "Số hóa đơn/biên bản"
    ]

    # Format header
    for cell in ws[1]:
        cell.font = BOLD_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
        if cell.value in new_columns:
            cell.fill = NEW_COL_HEADER_FILL
        else:
            cell.fill = HEADER_FILL

    ws.freeze_panes = "A2"

    # Set column widths (approximate from v3.1 + new columns)
    column_widths = {
        "A": 5,   # STT
        "B": 12,  # Ngày nhập
        "C": 12,  # Mã HC
        "D": 30,  # Tên NL
        "E": 30,  # Tên NL (kế toán)
        "F": 25,  # Tên Công ty
        "G": 15,  # Số lô
        "H": 12,  # Số lượng (kg)
        "I": 12,  # Số pack về
        "J": 12,  # Ngày SX
        "K": 12,  # HSD
        "L": 12,  # HSD còn lại
        "M": 15,  # Tỉ trọng
        "N": 15,  # Tỉ lệ
        "O": 15,  # Trọng lượng riêng
        "P": 20,  # Hình dạng hóa chất
        "Q": 20,  # Số hóa đơn/biên bản
    }
    for col, width in column_widths.items():
        ws.column_dimensions[col].width = width

    # Format rows
    hsd_col_idx = COLUMNS.index("HSD") + 1
    hsd_remain_col_idx = COLUMNS.index("HSD còn lại") + 1

    for row_idx, row in enumerate(ws.iter_rows(min_row=2, max_col=len(COLUMNS)), start=2):
        for cell in row:
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            
        hsd_remain_cell = ws.cell(row=row_idx, column=hsd_remain_col_idx)
        hsd_cell = ws.cell(row=row_idx, column=hsd_col_idx)

        # Highlight HSD < 90 days
        try:
            if hsd_remain_cell.value is not None and float(hsd_remain_cell.value) < 90:
                hsd_remain_cell.fill = RED_FILL
                hsd_remain_cell.font = WHITE_FONT
                hsd_cell.fill = RED_FILL
                hsd_cell.font = WHITE_FONT
        except ValueError:
            pass

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output

def create_excel_response(records: list[dict], filename: str = None) -> FileResponse:
    if not filename:
        current_date_str = timezone.now().strftime("%Y%m%d_%H%M%S")
        filename = f"KetQua_NhapNL_{current_date_str}.xlsx"
        
    excel_file = generate_excel(records)
    response = FileResponse(excel_file, content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
