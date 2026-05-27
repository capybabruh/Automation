from datetime import timedelta

from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.utils import timezone


SETTINGS_SESSION_KEY = "materialocr_settings_v1"
MISTRAL_API_KEY_FIELD = "mistral_api_key"


def _decode_settings(session_data):
    store = SessionStore()
    try:
        return store.decode(session_data) or {}
    except Exception:
        return {}


def _encode_settings(data):
    store = SessionStore()
    return store.encode(data)


def get_saved_api_key():
    try:
        session = Session.objects.get(session_key=SETTINGS_SESSION_KEY)
    except Session.DoesNotExist:
        return ""

    if session.expire_date <= timezone.now():
        return ""

    data = _decode_settings(session.session_data)
    return str(data.get(MISTRAL_API_KEY_FIELD, "")).strip()


def save_api_key(api_key):
    api_key = (api_key or "").strip()
    if len(api_key) < 8:
        raise ValueError("API key qua ngan hoac dang trong.")

    data = {MISTRAL_API_KEY_FIELD: api_key}
    Session.objects.update_or_create(
        session_key=SETTINGS_SESSION_KEY,
        defaults={
            "session_data": _encode_settings(data),
            "expire_date": timezone.now() + timedelta(days=3650),
        },
    )
    return api_key


def mask_api_key(api_key):
    api_key = (api_key or "").strip()
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return f"{api_key[:4]}...{api_key[-4:]}"


def get_api_key_status():
    api_key = get_saved_api_key()
    return {
        "has_api_key": bool(api_key),
        "masked_api_key": mask_api_key(api_key),
    }
