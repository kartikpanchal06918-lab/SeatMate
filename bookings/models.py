import uuid
from django.db import models
from django.conf import settings
from django.utils import timezone
from movies.models import Show,Seat
class Booking(models.Model):
 STATUS=[('PENDING','Pending payment'),('CONFIRMED','Confirmed'),('CANCELLED','Cancelled'),('EXPIRED','Expired'),('REFUNDED','Refunded')]
 id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False); user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='bookings'); show=models.ForeignKey(Show,on_delete=models.PROTECT,related_name='bookings'); seats=models.ManyToManyField(Seat,through='BookingSeat'); status=models.CharField(max_length=12,choices=STATUS,default='PENDING',db_index=True); total=models.DecimalField(max_digits=10,decimal_places=2); hold_expires_at=models.DateTimeField(null=True,blank=True,db_index=True); created_at=models.DateTimeField(auto_now_add=True,db_index=True); confirmed_at=models.DateTimeField(null=True,blank=True,db_index=True); ticket_file=models.FileField(upload_to='tickets/',blank=True)
 class Meta: indexes=[models.Index(fields=['status','created_at']),models.Index(fields=['show','status'])]
 def __str__(self): return str(self.id)
class BookingSeat(models.Model):
 booking=models.ForeignKey(Booking,on_delete=models.CASCADE); seat=models.ForeignKey(Seat,on_delete=models.PROTECT); price=models.DecimalField(max_digits=8,decimal_places=2)
 class Meta: constraints=[models.UniqueConstraint(fields=['booking','seat'],name='unique_booking_seat')]
class SeatHold(models.Model):
 show=models.ForeignKey(Show,on_delete=models.CASCADE,related_name='holds'); seat=models.ForeignKey(Seat,on_delete=models.CASCADE); user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE); booking=models.ForeignKey(Booking,on_delete=models.CASCADE,related_name='holds'); expires_at=models.DateTimeField(db_index=True); created_at=models.DateTimeField(auto_now_add=True)
 class Meta: constraints=[models.UniqueConstraint(fields=['show','seat'],name='one_active_hold_per_show_seat')]; indexes=[models.Index(fields=['expires_at','show'])]
class Payment(models.Model):
 STATUS=[('CREATED','Created'),('AUTHORIZED','Authorized'),('CAPTURED','Captured'),('FAILED','Failed'),('CANCELLED','Cancelled'),('REFUND_PENDING','Refund pending'),('REFUNDED','Refunded')]
 booking=models.ForeignKey(Booking,on_delete=models.PROTECT,related_name='payments'); provider=models.CharField(max_length=20,default='razorpay'); provider_order_id=models.CharField(max_length=120,blank=True,db_index=True); transaction_id=models.CharField(max_length=120,blank=True,db_index=True); amount=models.DecimalField(max_digits=10,decimal_places=2); status=models.CharField(max_length=20,choices=STATUS,default='CREATED',db_index=True); idempotency_key=models.CharField(max_length=120,unique=True,default=uuid.uuid4); created_at=models.DateTimeField(auto_now_add=True); updated_at=models.DateTimeField(auto_now=True,db_index=True)
 class Meta: indexes=[models.Index(fields=['status','created_at']),models.Index(fields=['status','updated_at'])]
