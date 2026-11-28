from django.db import models
from django.contrib.auth.models import User
class Payment(models.Model):
  STATUS_CHOICES = (
      ('Pending', 'Pending'),
      ('Success', 'Success'),
      ('Failed','Failed'),
    
    
    
  )
  order_id = models.CharField(max_length=100, unique=True, db_index=True)
  payment_id = models.CharField(max_length=100, blank=True, null=True)
  signature = models.CharField(max_length=255, blank=True, null=True)
  amount= models.DecimalField(max_digits=10, decimal_places=2)
  currency = models.CharField(max_length=10, default='INR')
  status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
  created_at = models.DateTimeField(auto_now_add=True)
  updated_at = models.DateTimeField(auto_now=True)
  user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
  def __str__(self):
      return f"Order:{self.order_id}|{self.amount}{self.currency}|{self.status}"
class Wallet(models.Model):
  user = models.OneToOneField(User, on_delete=models.CASCADE)
  balance = models.FloatField(default=0.0)   
  upi_id = models.CharField( max_length=50, unique = True, blank =True)
  upi_pin = models.CharField(max_length=10, default="9856") 
  phone_number = models.CharField(max_length=10, default="4566488554") 
  def save(self ,*args, **kwargs):
    if not self.upi_id:
      self.upi_id = f"{self.user.username}@bharatpay"
      super(). save(*args, **kwargs)
      def __str__(self):
          return f"{self.user.username} - Rs{self.balance} ({self.upi_id})"
        
class Payment(models.Model):
          user = models.ForeignKey(User, on_delete=models.CASCADE)
          order_id = models.CharField(max_length=100)
          amount = models.FloatField()
          status = models.CharField(max_length=20, default="Pending")
          created_at = models.DateTimeField(auto_now_add=True)
          
class UtilityPayment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    service_type = models.CharField(max_length=50)
    opeartor = models.CharField(max_length=50)
    consumer_number = models.CharField(max_length=50)
    amount = models.FloatField()
    status = models.CharField(max_length=20, default="Success")
    created_at = models.DateTimeField(auto_now_add=True)          
      
    
    # Create your models here.
