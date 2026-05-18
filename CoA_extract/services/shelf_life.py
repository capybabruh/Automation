"""
shelf_life.py — Smart parser tính HSD còn lại.

Hỗ trợ các format:
  1. Date cụ thể:       "2027-12-29", "7/28/2025", "29-12-2027"
  2. Duration tương đối: "2 years from manufacturing date", "2 years", "One year from DOM..."
  3. Duration + months:  "18 months", "6 months from DOM"

Trả về dict: {
    'expiry_date':    "2027-12-29"   | None,
    'remaining_days': 580            | None,
    'remaining_text': "1 năm 7 tháng 11 ngày" | "Đã hết hạn" | "Không xác định",
    'status':         'valid' | 'expired' | 'warning' | 'unknown'
}
"""

import re
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from dateutil import parser as dateutil_parser

# --- Mapping text → số ---
WORD_TO_NUM = {
    'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
    'eleven': 11, 'twelve': 12, 'a': 1, 'an': 1,
    'một': 1, 'hai': 2, 'ba': 3, 'bốn': 4, 'năm': 5,
    'sáu': 6, 'bảy': 7, 'tám': 8, 'chín': 9, 'mười': 10,
}

# --- Regex patterns cho duration ---
# Matches: "2 years", "one year", "18 months", "a year", "3 năm"
DURATION_PATTERN = re.compile(
    r'(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a|an'
    r'|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)'
    r'\s*'
    r'(years?|months?|days?|năm|tháng|ngày)',
    re.IGNORECASE
)


def _try_parse_date(text: str) -> date | None:
    """Thử parse string thành date object."""
    if not text or not text.strip():
        return None
    
    text = text.strip()
    
    # Thử các format phổ biến trước
    common_formats = [
        '%Y-%m-%d',     # 2027-12-29
        '%m/%d/%Y',     # 7/28/2025
        '%d/%m/%Y',     # 28/07/2025
        '%d-%m-%Y',     # 29-12-2027
        '%Y/%m/%d',     # 2027/12/29
        '%d.%m.%Y',     # 29.12.2027
        '%B %d, %Y',    # December 29, 2027
        '%b %d, %Y',    # Dec 29, 2027
    ]
    
    for fmt in common_formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    
    # Fallback: dateutil fuzzy parse
    try:
        parsed = dateutil_parser.parse(text, fuzzy=True, dayfirst=False)
        return parsed.date()
    except (ValueError, TypeError, OverflowError):
        return None


def _extract_duration(text: str) -> relativedelta | None:
    """Trích xuất duration từ text dạng '2 years', 'One year', '18 months'."""
    if not text:
        return None
    
    matches = DURATION_PATTERN.findall(text)
    if not matches:
        return None
    
    total_years = 0
    total_months = 0
    total_days = 0
    
    for num_str, unit in matches:
        # Convert text → number
        num_str_lower = num_str.lower()
        if num_str_lower in WORD_TO_NUM:
            num = WORD_TO_NUM[num_str_lower]
        else:
            try:
                num = int(num_str)
            except ValueError:
                continue
        
        # Classify unit
        unit_lower = unit.lower()
        if unit_lower in ('year', 'years', 'năm'):
            total_years += num
        elif unit_lower in ('month', 'months', 'tháng'):
            total_months += num
        elif unit_lower in ('day', 'days', 'ngày'):
            total_days += num
    
    if total_years == 0 and total_months == 0 and total_days == 0:
        return None
    
    return relativedelta(years=total_years, months=total_months, days=total_days)


def _format_remaining(delta_days: int) -> str:
    """Format số ngày còn lại thành text dễ đọc."""
    if delta_days < 0:
        abs_days = abs(delta_days)
        years, remainder = divmod(abs_days, 365)
        months, days = divmod(remainder, 30)
        parts = []
        if years:
            parts.append(f"{years} năm")
        if months:
            parts.append(f"{months} tháng")
        if days or not parts:
            parts.append(f"{days} ngày")
        return f"Đã hết hạn {' '.join(parts)}"
    
    years, remainder = divmod(delta_days, 365)
    months, days = divmod(remainder, 30)
    parts = []
    if years:
        parts.append(f"{years} năm")
    if months:
        parts.append(f"{months} tháng")
    if days or not parts:
        parts.append(f"{days} ngày")
    return ' '.join(parts)


def calculate_shelf_life_remaining(
    date_produced_str: str | None,
    shelf_life_str: str | None,
    reference_date: date | None = None
) -> dict:
    """
    Tính HSD còn lại.
    
    Args:
        date_produced_str: Ngày sản xuất (string)
        shelf_life_str:    HSD — có thể là date cụ thể hoặc duration text
        reference_date:    Ngày so sánh (mặc định = today)
    
    Returns:
        dict với keys: expiry_date, remaining_days, remaining_text, status
    """
    today = reference_date or date.today()
    
    result = {
        'expiry_date': None,
        'remaining_days': None,
        'remaining_text': 'Không xác định',
        'status': 'unknown'
    }
    
    if not shelf_life_str or str(shelf_life_str).strip().lower() in ('', '-', 'null', 'none', 'n/a'):
        return result
    
    shelf_life_str = str(shelf_life_str).strip()
    
    # === Bước 1: Thử parse duration từ text TRƯỚC ===
    # (Phải check trước vì dateutil fuzzy parse sẽ sai khi gặp "2 years from..."
    #  → nó parse "2" thành ngày và đoán sai hoàn toàn)
    duration = _extract_duration(shelf_life_str)
    
    if duration:
        # Cần ngày sản xuất để tính
        dom = _try_parse_date(str(date_produced_str)) if date_produced_str else None
        
        if dom:
            expiry_date = dom + duration
            result['expiry_date'] = expiry_date.isoformat()
            delta = (expiry_date - today).days
            result['remaining_days'] = delta
            result['remaining_text'] = _format_remaining(delta)
            
            if delta < 0:
                result['status'] = 'expired'
            elif delta <= 90:
                result['status'] = 'warning'
            else:
                result['status'] = 'valid'
        else:
            # Có duration nhưng không có ngày SX → chỉ ghi nhận duration
            result['remaining_text'] = f'Cần ngày SX (HSD: {shelf_life_str})'
            result['status'] = 'unknown'
        
        return result
    
    # === Bước 2: Thử parse HSD như date cụ thể ===
    expiry_date = _try_parse_date(shelf_life_str)
    
    if expiry_date:
        # Thành công → tính trực tiếp
        result['expiry_date'] = expiry_date.isoformat()
        delta = (expiry_date - today).days
        result['remaining_days'] = delta
        result['remaining_text'] = _format_remaining(delta)
        
        if delta < 0:
            result['status'] = 'expired'
        elif delta <= 90:
            result['status'] = 'warning'  # Sắp hết hạn (< 3 tháng)
        else:
            result['status'] = 'valid'
        return result
    
    # === Bước 3: Không parse được gì ===
    result['remaining_text'] = f'Không parse được: {shelf_life_str[:50]}'
    return result


def enrich_row_with_shelf_life(row: dict, reference_date: date | None = None) -> dict:
    """
    Thêm các trường HSD computed vào row data.
    Gọi hàm này sau khi merge xong mỗi row.
    """
    sl_info = calculate_shelf_life_remaining(
        date_produced_str=row.get('date_produced'),
        shelf_life_str=row.get('shelf_life'),
        reference_date=reference_date
    )
    
    row['expiry_date_computed'] = sl_info['expiry_date'] or ''
    row['remaining_days'] = sl_info['remaining_days'] if sl_info['remaining_days'] is not None else ''
    row['remaining_text'] = sl_info['remaining_text']
    row['shelf_life_status'] = sl_info['status']
    
    return row
