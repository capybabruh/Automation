from mistralai.client import Mistral
import os
import re
import json
import base64

import environ
from pathlib import Path

# Load env variables
env = environ.Env()
BASE_DIR = Path(os.environ.get("APP_BASE_DIR", Path(__file__).resolve().parent.parent.parent))
env_file = str(BASE_DIR / ".env")
if Path(env_file).exists():
    environ.Env.read_env(env_file)

API_KEY = env("MISTRAL_API_KEY", default="")
COLUMNS = [
    'company_name', 'product_name', 'lot_no', 'date_produced', 'shelf_life',
    'quantity', 'pack_quantity', 'density', 'ratio', 'specific_gravity'
]

def run_ocr_and_extract(pdf_bytes: bytes) -> list[dict]:
    if not API_KEY:
        raise ValueError("MISTRAL_API_KEY is not set")
    client = Mistral(api_key=API_KEY)
    pdf_base64 = base64.b64encode(pdf_bytes).decode('utf-8')

    ocr_response = client.ocr.process(
        model="mistral-ocr-latest",
        document={
            "type": "document_url",
            "document_url": f"data:application/pdf;base64,{pdf_base64}"
        },
        document_annotation_format={
            "type": "json_schema",
            "json_schema": {
                "name": "document_extraction",
                "schema": {
                    "type": "object",
                    "properties": {
                        "results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "company_name":     {"type": ["string", "null"]},
                                    "product_name":     {"type": ["string", "null"]},
                                    "lot_no":           {"type": ["string", "null"]},
                                    "date_produced":    {"type": ["string", "null"]},
                                    "shelf_life":       {"type": ["string", "null"]},
                                    "quantity":         {"type": ["string", "null"], "description": "So luong (trong bien ban ban hang)"},
                                    "pack_quantity":    {"type": ["string", "null"], "description": "So pack/bao/kien (trong bien ban ban hang)"},
                                    "density":          {"type": ["string", "null"], "description": "Ti trong (trong CoA)"},
                                    "ratio":            {"type": ["string", "null"], "description": "Ti le / Ham luong (trong CoA)"},
                                    "specific_gravity": {"type": ["string", "null"], "description": "Trong luong rieng (trong CoA)"}
                                }
                            }
                        }
                    }
                }
            }
        }
    )

    annotation = ocr_response.document_annotation
    if isinstance(annotation, str):
        annotation = json.loads(annotation)

    return annotation.get("results", [])
