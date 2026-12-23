import json, hmac, hashlib, csv, logging
from datetime import datetime, time, timedelta, date
from django.conf import settings
from django.http import JsonResponse, HttpResponse, HttpResponseForbidden
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Count, Q, Avg, F, ExpressionWrapper, IntegerField
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth, TruncYear, ExtractHour
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Booking, Payment, BookingSeat, SeatHold
from .services import create_hold, SeatUnavailable, confirm_payment, expire_booking
from .tickets import build_ticket
from .tasks import email_ticket

logger=logging.getLogger(__name__)
def queue_ticket_email(booking_id):
    try:
        email_ticket.delay(str(booking_id))
    except Exception:
        logger.exception('Could not enqueue SeatMate ticket email for booking %s', booking_id)

@login_required
@require_POST
def hold_seats(request,show_id):
    try:
        ids=request.POST.getlist('seats')
        booking=create_hold(user=request.user,show_id=show_id,seat_ids=ids)
        return JsonResponse({'booking_id':str(booking.id),'total':str(booking.total),'expires_at':booking.hold_expires_at.isoformat(),'checkout_url':f'/booking/checkout/{booking.id}/'})
    except Exception as exc:
        return JsonResponse({'error':str(exc)},status=409)

@login_required
def checkout(request,booking_id):
    booking=get_object_or_404(Booking.objects.select_related('show__movie'),user=request.user,pk=booking_id,status='PENDING')
    if not booking.hold_expires_at or booking.hold_expires_at<=timezone.now():
        expire_booking(booking.id)
        return HttpResponse('Reservation expired. Please select seats again.',status=410)
    payment=booking.payments.order_by('-created_at').first()
    if not payment or payment.status in ['FAILED','CANCELLED']:
        payment=Payment.objects.create(booking=booking,amount=booking.total)
    order={}
    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
        import razorpay
        client=razorpay.Client(auth=(settings.RAZORPAY_KEY_ID,settings.RAZORPAY_KEY_SECRET))
        if not payment.provider_order_id:
            order=client.order.create({'amount':int(booking.total*100),'currency':'INR','receipt':str(booking.id),'payment_capture':1})
            payment.provider_order_id=order['id']; payment.save(update_fields=['provider_order_id'])
    else:
        messages.warning(request,'Payment gateway is not configured. Add Razorpay test keys in .env to enable online checkout.')
    return render(request,'bookings/checkout.html',{'booking':booking,'payment':payment,'razorpay_key':settings.RAZORPAY_KEY_ID,'amount_paise':int(booking.total*100)})

@login_required
@require_POST
def verify_payment(request):
    import razorpay
    data=request.POST
    try:
        client=razorpay.Client(auth=(settings.RAZORPAY_KEY_ID,settings.RAZORPAY_KEY_SECRET))
        client.utility.verify_payment_signature({'razorpay_order_id':data['razorpay_order_id'],'razorpay_payment_id':data['razorpay_payment_id'],'razorpay_signature':data['razorpay_signature']})
        payment=get_object_or_404(Payment,provider_order_id=data['razorpay_order_id'],booking__user=request.user)
        provider_payment=client.payment.fetch(data['razorpay_payment_id'])
        if provider_payment.get('order_id') != payment.provider_order_id or int(provider_payment.get('amount',0)) != int(payment.amount*100) or provider_payment.get('currency') != 'INR':
            return JsonResponse({'ok':False,'error':'Payment order, amount or currency verification failed.'},status=400)
        if provider_payment.get('status') != 'captured':
            return JsonResponse({'ok':False,'error':'Payment is not captured yet. Please wait for confirmation.'},status=400)
        was_captured=payment.status=='CAPTURED'
        booking=confirm_payment(payment=payment,transaction_id=data['razorpay_payment_id'])
        if not was_captured:
            queue_ticket_email(booking.id)
        return JsonResponse({'ok':True,'redirect':'/booking/history/'})
    except Exception as exc:
        return JsonResponse({'ok':False,'error':str(exc)},status=400)

@login_required
@require_POST
def payment_failed(request,booking_id):
    booking=get_object_or_404(Booking,user=request.user,pk=booking_id,status='PENDING')
    payment=booking.payments.order_by('-created_at').first()
    if payment and payment.status!='CAPTURED':
        payment.status='FAILED'; payment.save(update_fields=['status','updated_at'])
    booking.status='EXPIRED'; booking.save(update_fields=['status']); booking.holds.all().delete()
    return JsonResponse({'ok':True,'message':'Payment failed. Seats have been released.'})

@login_required
@require_POST
def cancel_payment(request,booking_id):
    booking=get_object_or_404(Booking,user=request.user,pk=booking_id,status='PENDING')
    payment=booking.payments.order_by('-created_at').first()
    if payment and payment.status!='CAPTURED':
        payment.status='CANCELLED'; payment.save(update_fields=['status','updated_at'])
    booking.status='CANCELLED'; booking.save(update_fields=['status']); booking.holds.all().delete()
    messages.info(request,'Checkout cancelled and reserved seats released.')
    return redirect('booking_history')

@csrf_exempt
@require_POST
def razorpay_webhook(request):
    secret=settings.RAZORPAY_WEBHOOK_SECRET
    if not secret: return HttpResponseForbidden('Webhook secret not configured')
    signature=request.headers.get('X-Razorpay-Signature','')
    expected=hmac.new(secret.encode(),request.body,hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature,expected): return HttpResponseForbidden('Invalid signature')
    payload=json.loads(request.body or '{}')
    entity=payload.get('payload',{}).get('payment',{}).get('entity',{})
    order_id=entity.get('order_id')
    payment=Payment.objects.filter(provider_order_id=order_id).select_related('booking').first() if order_id else None
    if not payment: return HttpResponse('ok')
    event=payload.get('event')
    if event=='payment.captured':
        try:
            if int(entity.get('amount',0)) != int(payment.amount*100): return HttpResponseForbidden('Amount mismatch')
            already=payment.status=='CAPTURED'
            booking=confirm_payment(payment=payment,transaction_id=entity.get('id',''))
            if not already:
                queue_ticket_email(booking.id)
        except SeatUnavailable:
            pass
    elif event in ('payment.failed','payment.authorized'):
        if event=='payment.failed' and payment.status!='CAPTURED':
            payment.status='FAILED'; payment.transaction_id=entity.get('id',''); payment.save(update_fields=['status','transaction_id','updated_at'])
            Booking.objects.filter(pk=payment.booking_id,status='PENDING').update(status='EXPIRED')
            SeatHold.objects.filter(booking_id=payment.booking_id).delete()
        elif event=='payment.authorized' and payment.status=='CREATED':
            payment.status='AUTHORIZED'; payment.transaction_id=entity.get('id',''); payment.save(update_fields=['status','transaction_id','updated_at'])
    return HttpResponse('ok')

@login_required
def booking_history(request):
    bookings=Booking.objects.filter(user=request.user).select_related('show__movie','show__screen__theater').prefetch_related('seats','payments').order_by('-created_at')
    return render(request,'bookings/history.html',{'bookings':bookings})

@login_required
def download_ticket(request,booking_id):
    booking=get_object_or_404(Booking,user=request.user,pk=booking_id,status='CONFIRMED')
    if not booking.ticket_file: build_ticket(booking)
    from django.http import FileResponse
    return FileResponse(booking.ticket_file.open('rb'),as_attachment=True,filename=f'SeatMate-{booking.id}.pdf')

def admin_required(user): return user.is_staff and user.has_perm('bookings.view_booking')

def _datetime_range(qs,request,field):
    start=parse_date(request.GET.get('start',''))
    end=parse_date(request.GET.get('end',''))
    if start:
        start_dt=timezone.make_aware(datetime.combine(start,time.min),timezone.get_current_timezone())
        qs=qs.filter(**{f'{field}__gte':start_dt})
    if end:
        end_dt=timezone.make_aware(datetime.combine(end+timedelta(days=1),time.min),timezone.get_current_timezone())
        qs=qs.filter(**{f'{field}__lt':end_dt})
    return qs

def _date_filter(qs,request):
    return _datetime_range(qs,request,'confirmed_at')

@user_passes_test(admin_required)
def admin_report(request):
    from django.contrib.auth import get_user_model
    from movies.models import Show, Theater, Movie
    qs=_date_filter(Booking.objects.filter(status='CONFIRMED'),request)
    revenue=qs.aggregate(total=Sum('total'))['total'] or 0
    by_day=qs.annotate(day=TruncDate('confirmed_at')).values('day').annotate(total=Sum('total'),count=Count('id')).order_by('-day')[:90]
    weekly=qs.annotate(period=TruncWeek('confirmed_at')).values('period').annotate(total=Sum('total'),count=Count('id')).order_by('-period')[:26]
    monthly=qs.annotate(period=TruncMonth('confirmed_at')).values('period').annotate(total=Sum('total'),count=Count('id')).order_by('-period')[:24]
    yearly=qs.annotate(period=TruncYear('confirmed_at')).values('period').annotate(total=Sum('total'),count=Count('id')).order_by('-period')[:10]
    top_movies=qs.values('show__movie__title').annotate(bookings=Count('id'),revenue=Sum('total')).order_by('-bookings')[:10]
    top_theaters=qs.values('show__screen__theater__name').annotate(bookings=Count('id'),revenue=Sum('total')).order_by('-revenue')[:10]
    hourly=qs.annotate(hour=ExtractHour('confirmed_at')).values('hour').annotate(bookings=Count('id')).order_by('hour')
    show_qs=Show.objects.filter(is_active=True)
    show_qs=_datetime_range(show_qs,request,'starts_at')
    occupancy=show_qs.values('screen__theater__name').annotate(capacity=Sum(ExpressionWrapper(F('screen__rows')*F('screen__columns'),output_field=IntegerField())),sold=Count('bookings__bookingseat',filter=Q(bookings__status='CONFIRMED'))).order_by('-sold')
    user_qs=_datetime_range(get_user_model().objects.all(),request,'date_joined')
    users=user_qs.count()
    user_growth=user_qs.annotate(period=TruncMonth('date_joined')).values('period').annotate(users=Count('id')).order_by('-period')[:24]
    cancelled=_date_filter(Booking.objects.filter(status__in=['CANCELLED','EXPIRED']),request).count()
    payment_qs=Payment.objects.filter(status='REFUNDED')
    payment_qs=_datetime_range(payment_qs,request,'updated_at')
    refunded=payment_qs.aggregate(v=Sum('amount'))['v'] or 0
    pending_refunds=Payment.objects.filter(status='REFUND_PENDING')
    pending_refunds=_datetime_range(pending_refunds,request,'updated_at')
    refund_pending=pending_refunds.count()
    return render(request,'dashboard/report.html',{'count':qs.count(),'revenue':revenue,'by_day':by_day,'weekly':weekly,'monthly':monthly,'yearly':yearly,'top_movies':top_movies,'top_theaters':top_theaters,'hourly':hourly,'occupancy':occupancy,'new_users':users,'user_growth':user_growth,'cancelled':cancelled,'refunded':refunded,'refund_pending':refund_pending,'start':request.GET.get('start',''),'end':request.GET.get('end','')})

@user_passes_test(admin_required)
def export_report(request):
    qs=_date_filter(Booking.objects.filter(status='CONFIRMED'),request).select_related('user','show__movie','show__screen__theater').order_by('confirmed_at')
    response=HttpResponse(content_type='text/csv'); response['Content-Disposition']='attachment; filename="seatmate-report.csv"'
    writer=csv.writer(response); writer.writerow(['Booking ID','User','Movie','Theater','Confirmed At','Amount','Status'])
    for b in qs.iterator(chunk_size=2000): writer.writerow([b.id,b.user.username,b.show.movie.title,b.show.screen.theater.name,b.confirmed_at,b.total,b.status])
    return response


@user_passes_test(lambda u: u.is_staff and u.has_perm('bookings.view_booking'))
def verify_ticket(request):
    from django.core import signing
    token=request.GET.get('token','')
    try:
        booking_id=signing.loads(token,salt='seatmate.ticket',max_age=60*60*24*365)
        booking=Booking.objects.select_related('user','show__movie','show__screen__theater').get(pk=booking_id,status='CONFIRMED')
        valid=True
    except Exception:
        booking=None; valid=False
    return render(request,'bookings/verify_ticket.html',{'valid':valid,'booking':booking})
