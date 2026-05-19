from django.core.management.base import BaseCommand
from openpyxl import load_workbook
from CoA_extract.models import RawMaterial

class Command(BaseCommand):
    help = 'Import raw materials from an Excel file (.xlsx)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file', 
            type=str, 
            help='Đường dẫn đến file Excel (.xlsx) chứa danh sách nguyên liệu'
        )

    def handle(self, *args, **options):
        file_path = options['file']
        
        # Nếu user không truyền tham số --file, hiển thị prompt cho dán đường dẫn
        if not file_path:
            file_path = input("Vui lòng dán đường dẫn file Excel (.xlsx) vào đây: ").strip()
            # Xoá dấu ngoặc kép thừa khi user dùng "Copy as path" trên Windows
            file_path = file_path.strip('"').strip("'")
            
        if not file_path:
            self.stderr.write(self.style.ERROR("Đường dẫn không hợp lệ. Đã hủy lệnh."))
            return

        try:
            self.stdout.write(f"Đang đọc file: {file_path} ...")
            
            # Đọc file bằng openpyxl để tránh kéo dependency pandas vào bản .exe
            workbook = load_workbook(file_path, read_only=True, data_only=True)
            worksheet = workbook.active
            rows = worksheet.iter_rows(values_only=True)
            header = next(rows, None)
            
            # Xử lý các giá trị rỗng (None -> string trống)
            if not header or len(header) < 2:
                self.stderr.write(self.style.ERROR("File Excel phải có ít nhất 2 cột: Mã HC, Tên Nguyên Liệu"))
                return
                
            count_created = 0
            count_updated = 0
            
            # Giả định: Cột 0: Mã HC, Cột 1: Tên NL, Cột 2 (Nếu có): Tên Kế Toán
            for row in rows:
                ma_hc = "" if row[0] is None else str(row[0]).strip()
                ten_nl = "" if row[1] is None else str(row[1]).strip()
                ten_ke_toan = "" if len(row) <= 2 or row[2] is None else str(row[2]).strip()
                
                # Bỏ qua nếu dòng bị trống mã
                if not ma_hc or not ten_nl or ma_hc.lower() == 'nan' or ten_nl.lower() == 'nan':
                    continue
                    
                # Tạo hoặc Cập nhật vào DB
                obj, created = RawMaterial.objects.update_or_create(
                    ma_hc=ma_hc,
                    defaults={
                        'ten_nguyen_lieu': ten_nl,
                        'ten_ke_toan': ten_ke_toan
                    }
                )
                
                if created:
                    count_created += 1
                else:
                    count_updated += 1
                    
            self.stdout.write(self.style.SUCCESS(
                f"✅ Import hoàn tất: Đã THÊM MỚI {count_created} | CẬP NHẬT {count_updated} nguyên liệu vào cơ sở dữ liệu!"
            ))
            
        except FileNotFoundError:
            self.stderr.write(self.style.ERROR(f"❌ Không tìm thấy file tại đường dẫn: {file_path}"))
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"❌ Có lỗi xảy ra trong quá trình đọc: {e}"))
