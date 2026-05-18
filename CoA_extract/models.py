from django.db import models

# Create your models here.
class CoAModel(models.Model):
    company_name = models.CharField(max_length=100)
    product_name  = models.CharField(max_length=100)
    lot_no = models.CharField(max_length = 100)
    manufacture_date  = models.DateField(null = True, blank = True)
    exp_date = models.DateField(null = True,blank = True)
    shelf_life = models.CharField(max_length=50, null=True, blank=True)
    
    
    def __str__(self):
        return f"{self.company_name} - {self.product_name} - {self.lot_no}" 


class RawMaterial(models.Model):
    ma_hc = models.CharField(max_length=50, unique=True)
    ten_nguyen_lieu = models.CharField(max_length=500)
    ten_ke_toan = models.CharField(max_length=500, blank=True, null=True)

    def __str__(self):
        return f"{self.ma_hc} - {self.ten_nguyen_lieu}"

class MaterialAlias(models.Model):
    ocr_name = models.CharField(max_length=500, unique=True)
    matched_ma_hc = models.CharField(max_length=50)
    matched_ten_nl = models.CharField(max_length=500, blank=True, null=True)
    confidence = models.CharField(max_length=20, default="manual")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.ocr_name} -> {self.matched_ma_hc}"

class BatchJob(models.Model):
    name = models.CharField(max_length=255, default="New Batch")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, default="completed") # pending, processing, completed, failed
    total_files = models.IntegerField(default=2)

    def __str__(self):
        return f"Batch #{self.id} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"

class ExtractionResult(models.Model):
    batch = models.ForeignKey(BatchJob, on_delete=models.CASCADE, related_name='results')
    source_doc = models.CharField(max_length=50, default="Gộp CoA & BB")
    ma_hc = models.CharField(max_length=50, blank=True, null=True)
    ten_hc = models.CharField(max_length=500, blank=True, null=True)
    ten_ke_toan = models.CharField(max_length=500, blank=True, null=True)
    so_lo = models.CharField(max_length=100, blank=True, null=True)
    so_luong = models.CharField(max_length=50, blank=True, null=True)
    so_pack = models.CharField(max_length=50, blank=True, null=True)
    ngay_sx = models.CharField(max_length=50, blank=True, null=True)
    hsd = models.CharField(max_length=50, blank=True, null=True)
    cong_ty = models.CharField(max_length=255, blank=True, null=True)
    ti_trong = models.CharField(max_length=50, blank=True, null=True)
    ti_le = models.CharField(max_length=50, blank=True, null=True)
    trong_luong_rieng = models.CharField(max_length=50, blank=True, null=True)
    
    # Matching status
    match_confidence = models.CharField(max_length=20, default="unmatched") # exact, normalized, fuzzy, ai, unmatched

    def __str__(self):
        return f"Result {self.id} - {self.ten_hc}"