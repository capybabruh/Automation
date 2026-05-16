from django.shortcuts import render , get_object_or_404, get_list_or_404
from django.http import HttpResponse
from .models import CoAModel
from .services.ocr import run_ocr_and_extract

# Create your views here.
def index(request):
    my_name = "Pham Thanh Tung"
    context = {"name": my_name}
    return render(request,"CoA_extract/home.html",context)


def view_list(request):
    list_extract = CoAModel.objects.all()
    context = {"danh_sach_san_pham":list_extract}
    return render(request,"CoA_extract/info_list.html",context)

def view_ocr(request):
    # Chỉ xử lý POST
    if request.method != 'POST':
        return render(request, 'CoA_extract/info_list.html')

    # Lấy file từ form
    file = request.FILES.get('pdf')

    # Kiểm tra có file không
    if not file:
        return render(request, 'CoA_extract/home.html', {
            'error': 'Vui lòng chọn file PDF'
        })

    # Kiểm tra đúng định dạng PDF không
    if not file.name.endswith('.pdf'):
        return render(request, 'CoA_extract/home.html', {
            'error': 'Chỉ chấp nhận file PDF'
        })

    # Gọi hàm OCR — có thể lỗi nếu API có vấn đề
    try:
        pdf_bytes = file.read()
        result = run_ocr_and_extract(pdf_bytes)
    except Exception as e:
        return render(request, 'CoA_extract/home.html', {
            'error': f'Lỗi OCR: {str(e)}'
        })

    # Kiểm tra kết quả có dữ liệu không
    if not result:
        return render(request, 'CoA_extract/home.html', {
            'error': 'Không trích xuất được dữ liệu từ file này'
        })

    context = {
        'data': result,
        'file_name': file.name,
        'so_dong': len(result)
    }
    return render(request, 'CoA_extract/info_list.html', context)