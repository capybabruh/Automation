import re
import json
from typing import Optional
from dataclasses import dataclass

from CoA_extract.models import RawMaterial, MaterialAlias
from CoA_extract.services.ocr import create_mistral_client, get_mistral_api_key

@dataclass
class MaterialMatch:
    ma_hc: str
    ten_nguyen_lieu_db: str
    ten_ke_toan: str
    confidence: str
    score: float = 1.0

def normalize_name(name: str) -> str:
    """[FACT] Loại bỏ ký tự đặc biệt, đưa về chữ thường."""
    if not name:
        return ""
    name = name.lower()
    name = re.sub(r'[^\w\s]', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name

def keyword_overlap_score(name_a: str, name_b: str) -> float:
    """[FACT] Đếm từ > 2 ký tự, ưu tiên token thương mại/hoá chất."""
    if not name_a or not name_b:
        return 0.0
    set_a = set(word for word in normalize_name(name_a).split() if len(word) > 2)
    set_b = set(word for word in normalize_name(name_b).split() if len(word) > 2)
    if not set_a or not set_b:
        return 0.0
    intersection = set_a.intersection(set_b)
    union = set_a.union(set_b)
    return len(intersection) / len(union)

class MaterialLookupService:
    def __init__(self):
        # Tạm thời chưa dùng cache vì Django settings chưa config cache redis
        self._materials_cache = None

    def get_all_materials(self):
        if self._materials_cache is None:
            self._materials_cache = list(RawMaterial.objects.all())
        return self._materials_cache

    def lookup(self, ocr_name: str, use_ai: bool = True) -> Optional[MaterialMatch]:
        """5-step matching: Exact → Normalize → Alias → Fuzzy → AI."""
        ocr_name = (ocr_name or "").strip()
        if not ocr_name:
            return None

        # 1. Exact match
        exact = RawMaterial.objects.filter(ten_nguyen_lieu__iexact=ocr_name).first()
        if exact:
            return self._build_match(exact, "exact")

        # 2. Normalized match
        norm_ocr = normalize_name(ocr_name)
        for mat in self.get_all_materials():
            if normalize_name(mat.ten_nguyen_lieu) == norm_ocr:
                return self._build_match(mat, "normalized")

        # 3. Alias match
        alias = MaterialAlias.objects.filter(ocr_name__iexact=ocr_name).first()
        if not alias:
            alias = next(
                (
                    candidate
                    for candidate in MaterialAlias.objects.all()
                    if normalize_name(candidate.ocr_name) == norm_ocr
                ),
                None,
            )
        if alias:
            mat = RawMaterial.objects.filter(ma_hc__iexact=alias.matched_ma_hc).first()
            if mat:
                return self._build_match(mat, "alias")

        # 4. Fuzzy Match (Keyword overlap > 0.4)
        best_score = 0
        best_match = None
        for mat in self.get_all_materials():
            score = keyword_overlap_score(ocr_name, mat.ten_nguyen_lieu)
            if score > best_score:
                best_score = score
                best_match = mat

        if best_match and best_score >= 0.4:
            return self._build_match(best_match, "fuzzy", best_score)

        # 5. AI Match
        if use_ai:
            return self._ai_match(ocr_name)

        return None

    def _build_match(self, material: RawMaterial, confidence: str, score: float = 1.0) -> MaterialMatch:
        return MaterialMatch(
            ma_hc=material.ma_hc,
            ten_nguyen_lieu_db=material.ten_nguyen_lieu,
            ten_ke_toan=material.ten_ke_toan or "",
            confidence=confidence,
            score=score
        )

    def _ai_match(self, ocr_name: str) -> Optional[MaterialMatch]:
        materials = self.get_all_materials()
        if not materials:
            return None

        # Build list for prompt
        material_list = "\n".join([f"- {m.ma_hc}: {m.ten_nguyen_lieu}" for m in materials])
        prompt = f"""You are an AI assistant matching a raw material name from an OCR document to a database list.
Database:
{material_list}

Find the best match for the OCR name: "{ocr_name}".
Return ONLY a JSON object:
{{"match": true, "ma_hc": "...", "confidence_score": 0.9}}
If no good match, return {{"match": false}}"""

        try:
            api_key = get_mistral_api_key()
            if not api_key:
                raise ValueError("MISTRAL_API_KEY is not set")
            client = create_mistral_client(api_key)
            chat_payload = {
                "model": "mistral-large-latest",
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0,
            }
            if hasattr(client.chat, "complete"):
                response = client.chat.complete(**chat_payload)
            else:
                response = client.chat(**chat_payload)
            result = json.loads(response.choices[0].message.content)
            
            if result.get("match") and result.get("ma_hc") and result.get("confidence_score", 0) >= 0.6:
                ma_hc = result["ma_hc"]
                material = RawMaterial.objects.filter(ma_hc__iexact=ma_hc).first()
                if material:
                    # Auto-save alias
                    self.save_alias(ocr_name, ma_hc, material.ten_nguyen_lieu, "ai")
                    return self._build_match(material, "ai", result.get("confidence_score", 1.0))
        except Exception as e:
            # Catch lỗi API/JSON để tránh break flow
            print(f"AI Match failed: {e}")
            
        return None

    def save_alias(self, ocr_name: str, ma_hc: str, ten_nl: str, confidence: str = "manual"):
        MaterialAlias.objects.get_or_create(
            ocr_name=ocr_name,
            defaults={
                'matched_ma_hc': ma_hc,
                'matched_ten_nl': ten_nl,
                'confidence': confidence
            }
        )
