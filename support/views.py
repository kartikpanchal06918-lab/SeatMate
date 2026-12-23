import json
from django.http import JsonResponse
from django.shortcuts import render,redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import SupportTicket
FAQ=[
 (['booking','book ticket','reserve'], 'To book: choose a movie, select a show, choose seats, then complete payment within the 2-minute hold.'),
 (['payment failed','failed payment','failure'], 'A failed payment releases the temporary seat hold. Open Movies, choose the show again and reserve the seats to start a fresh payment attempt.'),
 (['payment','paid','money deducted','transaction'], 'If money was deducted but your booking is not confirmed, check Booking History first. Keep your payment reference and contact support if it remains pending. A late captured payment is flagged for refund reconciliation.'),
 (['ticket','download','pdf'], 'Open Booking History. Confirmed bookings have a Download Ticket link with a QR code.'),
 (['seat','availability','reserved','change seat'], 'Green seats are available, amber seats are temporarily held, and grey seats are booked. Holds expire after 2 minutes. Before payment, return to the seat map and choose your updated selection.'),
 (['qr','verify ticket'], 'Your PDF ticket contains a signed QR verification link. Cinema staff can scan it and open the staff-only verification page.'),
 (['refund','cancel'], 'Refund eligibility depends on the cinema and show policy. Create a support ticket with your booking ID for assistance.'),
 (['login','password','account'], 'Use the Forgot password link on the sign-in page to reset your password.'),
]
def chat(request):
 if request.method=='POST':
  try: data=json.loads(request.body or '{}')
  except (json.JSONDecodeError,UnicodeDecodeError): return JsonResponse({'reply':'I could not read that message. Please type it again.','matched':False},status=400)
  text=(data.get('message') or '').lower()
  for keys,answer in FAQ:
   if any(k in text for k in keys): return JsonResponse({'reply':answer,'matched':True})
  return JsonResponse({'reply':'I could not confidently resolve that. Please sign in and create a support ticket with your booking ID and a short description.','matched':False,'ticket_url':'/support/ticket/'})
 return render(request,'support/chat.html')
@login_required
def create_ticket(request):
 if request.method=='POST':
  SupportTicket.objects.create(user=request.user,subject=request.POST.get('subject','Booking support'),message=request.POST.get('message',''))
  messages.success(request,'Support ticket created. Our team can review it in the admin panel.'); return redirect('support_chat')
 return render(request,'support/ticket.html')