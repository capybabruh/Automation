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