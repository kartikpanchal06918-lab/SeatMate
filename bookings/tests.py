from datetime import timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from movies.models import Movie,Theater,Screen,Seat,Show
from .services import create_hold,SeatUnavailable,expire_booking
from .models import SeatHold
class SeatHoldTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username='viewer',password='StrongPass123!')
  self.movie=Movie.objects.create(title='Test Film',slug='test-film',synopsis='Test')
  self.theater=Theater.objects.create(name='Test Cinema',city='Delhi')
  self.screen=Screen.objects.create(theater=self.theater,name='Screen 1')
  self.seat=Seat.objects.create(screen=self.screen,row='A',number=1,price=200)
  self.show=Show.objects.create(movie=self.movie,screen=self.screen,starts_at=timezone.now()+timedelta(hours=2),ends_at=timezone.now()+timedelta(hours=4))
 def test_hold_is_created_for_two_minutes(self):
  booking=create_hold(user=self.user,show_id=self.show.id,seat_ids=[self.seat.id])
  self.assertEqual(SeatHold.objects.filter(booking=booking).count(),1)
  self.assertGreater(booking.hold_expires_at,timezone.now())
 def test_expired_booking_releases_hold(self):
  booking=create_hold(user=self.user,show_id=self.show.id,seat_ids=[self.seat.id])
  booking.hold_expires_at=timezone.now()-timedelta(seconds=1); booking.save()
  self.assertTrue(expire_booking(booking.id))
  self.assertEqual(booking.__class__.objects.get(pk=booking.pk).status,'EXPIRED')

class PaymentConfirmationTests(SeatHoldTests):
 def test_duplicate_confirmation_is_idempotent(self):
  from .models import Payment,BookingSeat
  from .services import confirm_payment
  booking=create_hold(user=self.user,show_id=self.show.id,seat_ids=[self.seat.id])
  payment=Payment.objects.create(booking=booking,amount=booking.total)
  first=confirm_payment(payment=payment,transaction_id='pay_test_001')
  second=confirm_payment(payment=payment,transaction_id='pay_test_001')
  self.assertEqual(first.pk,second.pk)
  self.assertEqual(BookingSeat.objects.filter(booking=booking).count(),1)
  self.assertEqual(payment.__class__.objects.get(pk=payment.pk).status,'CAPTURED')

 def test_late_capture_is_flagged_for_refund_reconciliation(self):
  from .models import Payment
  from .services import confirm_payment
  booking=create_hold(user=self.user,show_id=self.show.id,seat_ids=[self.seat.id])
  booking.hold_expires_at=timezone.now()-timedelta(seconds=1); booking.save(update_fields=['hold_expires_at'])
  payment=Payment.objects.create(booking=booking,amount=booking.total)
  with self.assertRaises(SeatUnavailable):
   confirm_payment(payment=payment,transaction_id='pay_late_001')
  self.assertEqual(Payment.objects.get(pk=payment.pk).status,'REFUND_PENDING')
