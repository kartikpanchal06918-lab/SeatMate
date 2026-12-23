from celery import shared_task
from django.utils import timezone
from .models import Booking,SeatHold
from .services import expire_booking
@shared_task
def expire_holds():
 ids=list(Booking.objects.filter(status='PENDING',hold_expires_at__lte=timezone.now()).values_list('id',flat=True)[:1000])
 for booking_id in ids: expire_booking(booking_id)
 SeatHold.objects.filter(expires_at__lte=timezone.now()).delete()
@shared_task(bind=True,max_retries=3,default_retry_delay=60)
def email_ticket(self,booking_id):
 from django.core.mail import EmailMessage
 from .models import Booking
 booking=Booking.objects.select_related('user','show__movie','show__screen__theater').get(pk=booking_id)
 try:
  if not booking.ticket_file:
   from .tickets import build_ticket
   build_ticket(booking)
  if not booking.user.email:
   return
  msg=EmailMessage('Your SeatMate ticket',f'Hello {booking.user.username}, your booking is confirmed. Booking ID: {booking.id}',to=[booking.user.email])
  with booking.ticket_file.open('rb') as f: msg.attach(f'SeatMate-{booking.id}.pdf',f.read(),'application/pdf')
  msg.send(fail_silently=False)
 except Exception as exc:
  raise self.retry(exc=exc)
