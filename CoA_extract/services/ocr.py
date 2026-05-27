import os
import re
import json
import base64
import sys
import urllib.error
import urllib.request

import environ
from pathlib import Path

ENV_VAR_NAME = "MISTRAL_API_KEY"
SOURCE_BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _runtime_base_dir() -> Path:
    """Return the runtime folder that should contain user-managed files."""
    if os.environ.get("APP_BASE_DIR"):
        return Path(os.environ["APP_BASE_DIR"]).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return SOURCE_BASE_DIR


BASE_DIR = _runtime_base_dir()


def _candidate_env_files() -> list[Path]:
    candidates = [
        BASE_DIR / ".env",
        Path.cwd() / ".env",
        SOURCE_BASE_DIR / ".env",
    ]

    if getattr(sys, "frozen", False):
        candidates.insert(1, Path(sys.executable).resolve().parent / ".env")

    seen = set()
    unique_candidates = []
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique_candidates.append(resolved)
    return unique_candidates


def _load_env_files() -> list[Path]:
    for candidate in _candidate_env_files():
        if candidate.exists():
            environ.Env.read_env(str(candidate), overwrite=True)
            return [candidate]
    return []


LOADED_ENV_FILES = _load_env_files()
env = environ.Env()


def get_mistral_api_key() -> str:
    try:
        from CoA_extract.services.api_key_store import get_saved_api_key

        saved_api_key = get_saved_api_key()
        if saved_api_key:
            return saved_api_key
    except Exception:
        pass

    return env(ENV_VAR_NAME, default="").strip()


def create_mistral_client(api_key: str):
    try:
        from mistralai import Mistral

        return Mistral(api_key=api_key)
    except ImportError:
        from mistralai.client import MistralClient

        return MistralClient(api_key=api_key)


def get_env_diagnostics() -> str:
    checked = ", ".join(str(path) for path in _candidate_env_files())
    loaded = ", ".join(str(path) for path in LOADED_ENV_FILES) or "none"
    return f"checked=[{checked}], loaded=[{loaded}]"


API_KEY = ""
COLUMNS = [
    'company_name', 'product_name', 'lot_no', 'date_produced', 'shelf_life',
    'quantity', 'pack_quantity', 'density', 'ratio', 'specific_gravity'
]


def _build_ocr_payload(pdf_bytes: bytes) -> dict:
    pdf_base64 = base64.b64encode(pdf_bytes).decode("utf-8")
    return {
        "model": "mistral-ocr-latest",
        "document": {
            "type": "document_url",
            "document_url": f"data:application/pdf;base64,{pdf_base64}",
        },
        "document_annotation_format": {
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
                                    "company_name": {"type": ["string", "null"]},
                                    "product_name": {"type": ["string", "null"]},
                                    "lot_no": {"type": ["string", "null"]},
                                    "date_produced": {"type": ["string", "null"]},
                                    "shelf_life": {"type": ["string", "null"]},
                                    "quantity": {
                                        "type": ["string", "null"],
                                        "description": "So luong (trong bien ban ban hang)",
                                    },
                                    "pack_quantity": {
                                        "type": ["string", "null"],
                                        "description": "So pack/bao/kien (trong bien ban ban hang)",
                                    },
                                    "density": {
                                        "type": ["string", "null"],
                                        "description": "Ti trong (trong CoA)",
                                    },
                                    "ratio": {
                                        "type": ["string", "null"],
                                        "description": "Ti le / Ham luong (trong CoA)",
                                    },
                                    "specific_gravity": {
                                        "type": ["string", "null"],
                                        "description": "Trong luong rieng (trong CoA)",
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }


def _call_mistral_ocr_rest(api_key: str, pdf_bytes: bytes) -> dict:
    request_body = json.dumps(_build_ocr_payload(pdf_bytes)).encode("utf-8")
    request = urllib.request.Request(
        "https://api.mistral.ai/v1/ocr",
        data=request_body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            response_body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Mistral OCR API error {exc.code}: {error_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Cannot connect to Mistral OCR API: {exc.reason}") from exc

    return json.loads(response_body)


def _extract_results_from_ocr_response(ocr_response: dict) -> list[dict]:
    annotation = ocr_response.get("document_annotation")
    if isinstance(annotation, str):
        annotation = json.loads(annotation)
    if isinstance(annotation, dict):
        return annotation.get("results", [])
    return []


def run_ocr_and_extract(pdf_bytes: bytes) -> list[dict]:
    api_key = get_mistral_api_key()
    if not api_key:
        raise ValueError(f"{ENV_VAR_NAME} is not set ({get_env_diagnostics()})")

    ocr_response = _call_mistral_ocr_rest(api_key, pdf_bytes)
    return _extract_results_from_ocr_response(ocr_response)
