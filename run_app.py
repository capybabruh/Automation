"""
run_app.py — Single entry point for PyInstaller .exe bundle.

Workflow:
  1. Detect BASE_DIR (frozen .exe vs. source)
  2. Setup Django
  3. Auto-migrate DB
  4. Auto-import materials from bundled Excel (if DB empty)
  5. Open browser → localhost:8000
  6. Run Django dev server
"""

import os
import shutil
import sys
import threading
import webbrowser
import time


def get_base_dir():
    """[FACT] Khi PyInstaller --onedir, sys.frozen = True, sys._MEIPASS = thư mục _internal."""
    if getattr(sys, 'frozen', False):
        # Khi chạy từ .exe: exe nằm ở dist/MaterialOCR/MaterialOCR.exe
        # BASE_DIR = thư mục chứa .exe (dist/MaterialOCR/)
        return os.path.dirname(sys.executable)
    else:
        # Dev mode: chạy trực tiếp từ source
        return os.path.dirname(os.path.abspath(__file__))


def get_resource_path(filename):
    """Return bundled resource path, falling back to the runtime directory."""
    candidates = []
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        candidates.append(os.path.join(sys._MEIPASS, filename))
    candidates.append(os.path.join(get_base_dir(), filename))

    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[-1]


def setup_environment():
    """Set up Django environment variables."""
    base_dir = get_base_dir()

    # Đảm bảo base_dir nằm đầu sys.path để Django tìm được modules
    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'processing_app.settings')

    # Set BASE_DIR override cho settings.py detect
    os.environ['APP_BASE_DIR'] = base_dir


def auto_migrate():
    """Tự chạy migrate để tạo/update DB schema."""
    from django.core.management import call_command
    from django.db import DEFAULT_DB_ALIAS, connections
    from django.db.migrations.executor import MigrationExecutor

    connection = connections[DEFAULT_DB_ALIAS]
    executor = MigrationExecutor(connection)
    targets = executor.loader.graph.leaf_nodes()
    migration_plan = executor.migration_plan(targets)

    if not migration_plan:
        print("[OK] Database schema is ready.")
        return

    print("[!] Migration is disabled in the packaged app.")
    sys.exit(1)
    print("[*] Đang kiểm tra và cập nhật cơ sở dữ liệu...")
    call_command('migrate', '--run-syncdb', verbosity=0)
    print("[✓] Cơ sở dữ liệu đã sẵn sàng.")


def ensure_runtime_database():
    """Create runtime DB from bundled template without running migrations."""
    db_path = os.path.join(get_base_dir(), 'db.sqlite3')
    if os.path.exists(db_path):
        print("[OK] Database is ready.")
        return

    template_path = get_resource_path('db_template.sqlite3')
    if not os.path.exists(template_path):
        print(f"[!] Missing bundled database template: {template_path}")
        print("    Rebuild the application with db_template.sqlite3 included.")
        sys.exit(1)

    shutil.copyfile(template_path, db_path)
    print("[OK] Created local database from bundled template.")


def auto_import_materials():
    """Import materials từ file Excel bundled nếu DB còn trống."""
    from CoA_extract.models import RawMaterial

    if RawMaterial.objects.exists():
        count = RawMaterial.objects.count()
        print(f"[✓] Đã có {count} nguyên liệu trong DB. Bỏ qua import.")
        return

    excel_path = get_resource_path('pif_raw_materials_final.xlsx')

    if not os.path.exists(excel_path):
        print(f"[!] Không tìm thấy file Excel: {excel_path}")
        print("    Bạn có thể import thủ công sau qua giao diện web.")
        return

    print(f"[*] Đang import nguyên liệu từ {os.path.basename(excel_path)}...")
    from django.core.management import call_command
    call_command('import_materials', file=excel_path, verbosity=1)


def open_browser_delayed(url, delay=1.5):
    """Mở browser sau delay ngắn để server kịp khởi động."""
    def _open():
        time.sleep(delay)
        print(f"[✓] Đang mở trình duyệt: {url}")
        webbrowser.open(url)
    thread = threading.Thread(target=_open, daemon=True)
    thread.start()


def run_server():
    """Chạy Django dev server."""
    from django.core.management import execute_from_command_line

    host = '127.0.0.1'
    port = '8000'

    print("=" * 50)
    print("  🧪 CoA Extract System")
    print(f"  🌐 http://{host}:{port}")
    print("  ⛔ Nhấn Ctrl+C để tắt server")
    print("=" * 50)

    # Mở browser
    open_browser_delayed(f'http://{host}:{port}')

    # Chạy server (blocking)
    sys.argv = ['manage.py', 'runserver', f'{host}:{port}', '--noreload']
    execute_from_command_line(sys.argv)


def main():
    try:
        setup_environment()

        ensure_runtime_database()

        import django
        django.setup()

        auto_import_materials()
        run_server()

    except KeyboardInterrupt:
        print("\n[✓] Server đã dừng.")
        sys.exit(0)
    except Exception as e:
        print(f"\n[✗] Lỗi nghiêm trọng: {e}")
        import traceback
        traceback.print_exc()
        input("\nNhấn Enter để đóng...")
        sys.exit(1)


if __name__ == '__main__':
    main()
