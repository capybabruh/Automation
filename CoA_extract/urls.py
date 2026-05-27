from django.urls import path

from . import views


urlpatterns = [
    path("", views.index, name="index"),
    path("CoA_extract/", views.index, name="index"),
    path("CoA_extract/list/", views.view_list, name="view_list"),
    path("CoA_extract/initialize/", views.initialize_materials, name="initialize_materials"),
    path("CoA_extract/api-key/", views.save_api_key, name="save_api_key"),
    path("CoA_extract/ocr/", views.view_ocr, name="ocr"),
    path("CoA_extract/review/", views.review_ocr_data, name="review_ocr_data"),
    path("CoA_extract/clear/", views.clear_ocr_data, name="clear_ocr_data"),
    path("CoA_extract/export/", views.export_excel, name="export_excel"),
]
