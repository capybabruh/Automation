from mistralai.client import Mistral
import re
import json
import base64

import environ
from pathlib import Path

# Load env variables
env = environ.Env()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
environ.Env.read_env(BASE_DIR / ".env")

API_KEY = env("MISTRAL_API_KEY", default="")
COLUMNS = ['company_name', 'product_name', 'lot_no', 'date_produced', 'shelf_life']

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
                "name": "coa_extraction",
                "schema": {
                    "type": "object",
                    "properties": {
                        "results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "company_name":  {"type": "string"},
                                    "product_name":  {"type": "string"},
                                    "lot_no":        {"type": "string"},
                                    "date_produced": {"type": "string"},
                                    "shelf_life":    {"type": "string"}
                                },
                                "required": COLUMNS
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
    

    
