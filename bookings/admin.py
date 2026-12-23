from django.contrib import admin, messages
from django.db import transaction
from .models import Booking, BookingSeat, SeatHold, Payment

class BookingSeatInline(admin.TabularInline):
    model=BookingSeat; extra=0; readonly_fields=('seat','price')

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display=('id','user','show','status','total','created_at','confirmed_at')
    list_filter=('status','created_at','confirmed_at')
    search_fields=('id','user__username','user__email','show__movie__title')
    readonly_fields=('id','created_at','confirmed_at')
    inlines=[BookingSeatInline]
    date_hierarchy='created_at'

@admin.action(description='Mark as refunded (only after refund is confirmed in Razorpay)')
def mark_payments_refunded(modeladmin, request, queryset):
    updated=0
    with transaction.atomic():
        for payment in queryset.select_related('booking').select_for_update():
            if payment.status in ['CAPTURED','REFUND_PENDING']:
                payment.status='REFUNDED'; payment.save(update_fields=['status','updated_at'])
                payment.booking.status='REFUNDED'; payment.booking.save(update_fields=['status'])
                updated+=1
    modeladmin.message_user(request,f'{updated} payment(s) marked refunded. Confirm provider-side refund first.',messages.SUCCESS)

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display=('booking','provider','provider_order_id','transaction_id','amount','status','updated_at')
    list_filter=('provider','status','updated_at')
    search_fields=('booking__id','transaction_id','provider_order_id')
    readonly_fields=('idempotency_key','created_at','updated_at')
    actions=[mark_payments_refunded]

@admin.register(SeatHold)
class SeatHoldAdmin(admin.ModelAdmin):
    list_display=('show','seat','user','booking','expires_at')
    list_filter=('expires_at',)
    search_fields=('user__username','show__movie__title','seat__row')
