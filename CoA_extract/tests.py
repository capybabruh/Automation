from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import MaterialAlias, RawMaterial
from .services.api_key_store import get_api_key_status, get_saved_api_key
from .services.db_connector import MaterialLookupService, keyword_overlap_score
from .views import SESSION_OCR_DATA_KEY


class PairUploadFlowTests(TestCase):
    def setUp(self):
        RawMaterial.objects.create(
            ma_hc="HC001",
            ten_nguyen_lieu="Citric Acid",
            ten_ke_toan="Citric Acid KT",
        )

    def _pdf(self, name):
        return SimpleUploadedFile(name, b"%PDF-1.4 synthetic test", content_type="application/pdf")

    @patch("CoA_extract.views.run_ocr_and_extract")
    def test_pair_upload_appends_rows_in_session(self, mock_ocr):
        mock_ocr.side_effect = [
            [{"product_name": "Citric Acid", "lot_no": "L001", "date_produced": "01/01/2026", "shelf_life": "2 years"}],
            [{"quantity": "25", "pack_quantity": "1"}],
            [{"product_name": "Citric Acid", "lot_no": "L002", "date_produced": "02/01/2026", "shelf_life": "2 years"}],
            [{"quantity": "50", "pack_quantity": "2"}],
        ]

        response_1 = self.client.post(
            reverse("ocr"),
            {"pdf_coa": self._pdf("coa-1.pdf"), "pdf_sales": self._pdf("bb-1.pdf")},
        )
        self.assertEqual(response_1.status_code, 200)
        self.assertEqual(len(self.client.session[SESSION_OCR_DATA_KEY]), 1)
        self.assertEqual(self.client.session[SESSION_OCR_DATA_KEY][0]["ma_hc"], "HC001")

        response_2 = self.client.post(
            reverse("ocr"),
            {"pdf_coa": self._pdf("coa-2.pdf"), "pdf_sales": self._pdf("bb-2.pdf")},
        )
        self.assertEqual(response_2.status_code, 200)
        self.assertEqual(len(self.client.session[SESSION_OCR_DATA_KEY]), 2)
        self.assertEqual(self.client.session[SESSION_OCR_DATA_KEY][1]["lot_no"], "L002")

    def test_export_post_applies_review_values_before_xlsx(self):
        session = self.client.session
        session[SESSION_OCR_DATA_KEY] = [
            {
                "source_doc": "Đã ghép CoA & BB",
                "product_name": "Citric Acid",
                "lot_no": "OLD",
                "date_produced": "01/01/2026",
                "shelf_life": "2 years",
            }
        ]
        session.save()

        response = self.client.post(
            reverse("export_excel"),
            {
                "rows-0-source_doc": "Đã ghép CoA & BB",
                "rows-0-product_name": "Citric Acid",
                "rows-0-lot_no": "REVIEWED",
                "rows-0-date_produced": "01/01/2026",
                "rows-0-shelf_life": "2 years",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            response["Content-Type"],
        )
        self.assertEqual(self.client.session[SESSION_OCR_DATA_KEY][0]["lot_no"], "REVIEWED")

    def test_review_fills_accounting_name_from_manual_ma_hc(self):
        session = self.client.session
        session[SESSION_OCR_DATA_KEY] = [
            {
                "source_doc": "Đã ghép CoA & BB",
                "product_name": "OCR name not matching DB",
                "ma_hc": "",
                "ten_ke_toan": "",
                "date_produced": "01/01/2026",
                "shelf_life": "2 years",
            }
        ]
        session.save()

        response = self.client.post(
            reverse("review_ocr_data"),
            {
                "rows-0-source_doc": "Đã ghép CoA & BB",
                "rows-0-product_name": "OCR name not matching DB",
                "rows-0-ma_hc": "HC001",
                "rows-0-date_produced": "01/01/2026",
                "rows-0-shelf_life": "2 years",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session[SESSION_OCR_DATA_KEY][0]["ten_ke_toan"], "Citric Acid KT")


class MaterialLookupServiceTests(TestCase):
    def test_fuzzy_score_uses_jaccard_to_reduce_single_token_false_positive(self):
        self.assertLess(keyword_overlap_score("Citric Acid", "Sulfuric Acid"), 0.4)
        self.assertLess(keyword_overlap_score("Coconut Oil", "Mineral Oil"), 0.4)
        self.assertGreaterEqual(keyword_overlap_score("Citric Acid", "Citric Acid Monohydrate"), 0.4)

    def test_fuzzy_does_not_match_when_only_generic_token_overlaps(self):
        RawMaterial.objects.create(
            ma_hc="HC001",
            ten_nguyen_lieu="Citric Acid",
            ten_ke_toan="Citric Acid KT",
        )

        match = MaterialLookupService().lookup("Sulfuric Acid", use_ai=False)

        self.assertIsNone(match)

    def test_normalized_alias_matches_ocr_spacing_and_punctuation_variants(self):
        RawMaterial.objects.create(
            ma_hc="HC001",
            ten_nguyen_lieu="Citric Acid",
            ten_ke_toan="Citric Acid KT",
        )
        MaterialAlias.objects.create(
            ocr_name="Citric Acid Monohydrate",
            matched_ma_hc="HC001",
            matched_ten_nl="Citric Acid",
            confidence="manual",
        )

        match = MaterialLookupService().lookup(" citric-acid monohydrate ", use_ai=False)

        self.assertIsNotNone(match)
        self.assertEqual(match.ma_hc, "HC001")
        self.assertEqual(match.confidence, "alias")


class ApiKeySettingsTests(TestCase):
    def test_save_api_key_stores_masked_local_setting(self):
        synthetic_api_key = "[SYNTHETIC]_mistral_api_key_123456"

        response = self.client.post(
            reverse("save_api_key"),
            {"mistral_api_key": synthetic_api_key},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(get_saved_api_key(), synthetic_api_key)
        self.assertEqual(
            get_api_key_status(),
            {
                "has_api_key": True,
                "masked_api_key": "[SYN...3456",
            },
        )
