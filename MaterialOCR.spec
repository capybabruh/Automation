# -*- mode: python ; coding: utf-8 -*-
"""
MaterialOCR.spec — PyInstaller build spec for CoA Extract System.

Build command:
  pyinstaller MaterialOCR.spec --noconfirm

Output:
  dist/MaterialOCR/MaterialOCR.exe
"""

import os
from PyInstaller.utils.hooks import collect_data_files

# --- Hidden imports: chỉ list những gì thực sự cần ---
all_hiddenimports = [
    # Django core
    'django',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.core.management.commands.migrate',
    'django.core.management.commands.runserver',
    'django.db.backends.sqlite3',
    'django.db.backends.sqlite3.base',
    'django.db.backends.sqlite3.operations',
    'django.db.backends.sqlite3.features',
    'django.db.backends.sqlite3.introspection',
    'django.db.backends.sqlite3.schema',
    'django.db.backends.sqlite3.creation',
    'django.db.backends.sqlite3.client',
    'django.template.loaders.app_directories',
    'django.template.loaders.filesystem',
    'django.middleware.security',
    'django.middleware.common',
    'django.middleware.csrf',
    'django.middleware.clickjacking',
    'django.contrib.sessions.middleware',
    'django.contrib.auth.middleware',
    'django.contrib.messages.middleware',
    'django.template.context_processors',
    'django.contrib.auth.context_processors',
    'django.contrib.messages.context_processors',
    'django.template.defaulttags',
    'django.template.defaultfilters',
    'django.template.loader_tags',
    'django.templatetags.static',
    'django.templatetags.i18n',

    # App modules
    'CoA_extract',
    'CoA_extract.apps',
    'CoA_extract.models',
    'CoA_extract.views',
    'CoA_extract.urls',
    'CoA_extract.admin',
    'CoA_extract.services',
    'CoA_extract.services.ocr',
    'CoA_extract.services.db_connector',
    'CoA_extract.services.excel_generator',
    'CoA_extract.services.shelf_life',
    'CoA_extract.management',
    'CoA_extract.management.commands',
    'CoA_extract.management.commands.import_materials',
    'CoA_extract.migrations',
    'CoA_extract.migrations.0001_initial',
    'CoA_extract.migrations.0002_rename_production_name_coamodel_product_name',
    'CoA_extract.migrations.0003_materialalias_rawmaterial',
    'CoA_extract.migrations.0004_batchjob_extractionresult',

    # Processing app
    'processing_app',
    'processing_app.settings',
    'processing_app.urls',
    'processing_app.wsgi',

    # Third-party dependencies
    'environ',
    'mistralai',
    'mistralai.client',
    'opentelemetry',
    'opentelemetry.baggage',
    'opentelemetry.context',
    'opentelemetry.propagate',
    'opentelemetry.trace',
    'openpyxl',
    'dateutil',
    'dateutil.relativedelta',
    'dateutil.parser',
    'tenacity',
    'whitenoise',
    'sqlite3',
]

# --- Data files ---
project_root = os.path.abspath('.')

datas = [
    # Django templates
    (os.path.join(project_root, 'CoA_extract', 'templates'),
     os.path.join('CoA_extract', 'templates')),

    # Django migrations (cần cho auto-migrate)
    (os.path.join(project_root, 'CoA_extract', 'migrations'),
     os.path.join('CoA_extract', 'migrations')),

    # Management commands
    (os.path.join(project_root, 'CoA_extract', 'management'),
     os.path.join('CoA_extract', 'management')),

    # Master data Excel
    (os.path.join(project_root, 'pif_raw_materials_final.xlsx'), '.'),

    # Pre-migrated SQLite template copied on first run
    (os.path.join(project_root, 'db_template.sqlite3'), '.'),
]

# Collect Django's own data files (templates, locale, etc.)
datas += collect_data_files('django', subdir='contrib')
datas += collect_data_files('django', subdir='conf')
datas += collect_data_files('django', subdir='db')


a = Analysis(
    ['run_app.py'],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=all_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # ==== EXCLUDE HEAVY PACKAGES NOT USED BY THIS PROJECT ====
        'torch', 'torch.*',
        'tensorflow', 'tensorflow.*',
        'tensorboard', 'tensorboard.*',
        'keras', 'keras.*',
        'torchaudio', 'torchaudio.*',
        'torchvision', 'torchvision.*',
        'numpy.testing',
        'numpy', 'numpy.*',
        'scipy', 'scipy.*',
        'matplotlib', 'matplotlib.*',
        'tkinter', 'tkinter.*',
        'pytest', 'pytest.*',
        'IPython', 'IPython.*',
        'notebook', 'notebook.*',
        'jupyter', 'jupyter.*',
        'sphinx', 'sphinx.*',
        'pyarrow', 'pyarrow.*',
        'pandas', 'pandas.*',
        'PIL', 'PIL.*', 'Pillow',
        'cv2', 'cv2.*',
        'sklearn', 'sklearn.*',
        'sympy', 'sympy.*',
        'accelerate', 'accelerate.*',
        'bitsandbytes', 'bitsandbytes.*',
        'faiss', 'faiss.*',
        'fastapi', 'fastapi.*',
        'flask', 'flask.*',
        'grpc', 'grpc.*',
        'h5py', 'h5py.*',
        'huggingface_hub', 'huggingface_hub.*',
        'langchain', 'langchain.*',
        'langchain_core', 'langchain_core.*',
        'langchain_text_splitters', 'langchain_text_splitters.*',
        'mcp', 'mcp.*',
        'nltk', 'nltk.*',
        'onnxruntime', 'onnxruntime.*',
        'opencv_python', 'opencv_python.*',
        'sentence_transformers', 'sentence_transformers.*',
        'sentry_sdk', 'sentry_sdk.*',
        'tokenizers', 'tokenizers.*',
        'transformers', 'transformers.*',
        'uvicorn', 'uvicorn.*',
        'jinja2',  # Django dùng DjangoTemplates, không dùng Jinja2
        'django.contrib.gis', 'django.contrib.gis.*',
        'django.contrib.postgres', 'django.contrib.postgres.*',
        'celery', 'celery.*',  # Không cần Celery trong .exe mode
        'redis', 'redis.*',   # Không cần Redis trong .exe mode
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MaterialOCR',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,   # True = hiện console window để xem logs
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon='icon.ico',  # Uncomment nếu có icon
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MaterialOCR',
)
