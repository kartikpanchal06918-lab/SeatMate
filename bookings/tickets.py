from io import BytesIO
import qrcode
from reportlab.lib.pagesizes import A5
from reportlab.pdfgen import canvas
from django.core.files.base import ContentFile
from django.utils import timezone
from django.core import signing
from django.conf import settings

def build_ticket(booking):
 from .models import BookingSeat
 buf=BytesIO(); c=canvas.Canvas(buf,pagesize=A5); w,h=A5
 show=booking.show; movie=show.movie; theater=show.screen.theater
 c.setTitle(f'SeatMate Ticket {booking.id}')
 c.setFont('Helvetica-Bold',18); c.drawString(35,h-45,'SEATMATE')
 c.setFont('Helvetica-Bold',14); c.drawString(35,h-78,movie.title[:48])
 c.setFont('Helvetica',10)
 lines=[f'Theater: {theater.name}, {theater.city}',f'Screen: {show.screen.name}',f'Show: {timezone.localtime(show.starts_at).strftime("%d %b %Y, %I:%M %p")}',f'Seats: {", ".join(str(x.seat) for x in BookingSeat.objects.filter(booking=booking).select_related("seat"))}',f'Booking ID: {booking.id}',f'Payment: {booking.payments.filter(status="CAPTURED").first().transaction_id}',f'Total: INR {booking.total}']
 y=h-110
 for line in lines: c.drawString(35,y,line[:75]); y-=22
 token=signing.dumps(str(booking.id),salt='seatmate.ticket')
 qr_value=f"{getattr(settings,'SITE_URL','http://127.0.0.1:8000').rstrip('/')}/booking/verify-ticket/?token={token}"
 qr=qrcode.make(qr_value); qbuf=BytesIO(); qr.save(qbuf,format='PNG'); qbuf.seek(0)
 from reportlab.lib.utils import ImageReader
 c.drawImage(ImageReader(qbuf),w-125,35,width=85,height=85)
 c.setFont('Helvetica-Oblique',8); c.drawString(35,35,'Present this QR code at the cinema entrance.')
 c.showPage(); c.save(); buf.seek(0)
 booking.ticket_file.save(f'ticket-{booking.id}.pdf',ContentFile(buf.read()),save=True)
 return booking.ticket_file
