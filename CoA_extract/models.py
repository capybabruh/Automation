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
            