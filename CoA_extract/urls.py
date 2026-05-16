from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),                           # trang chủ
    path('CoA_extract/', views.index, name='index'),               # trang chủ
    path('CoA_extract/list/', views.view_list, name='view_list'),  # danh sách
    path('CoA_extract/ocr/', views.view_ocr, name='ocr'),          # xử lý OCR
]