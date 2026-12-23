
from datetime import timedelta
from decimal import Decimal

from django.db import transaction, IntegrityError
from django.utils import timezone

from movies.models import Seat, Show
from .models import Booking, BookingSeat, SeatHold, Payment


class SeatUnavailable(Exception):
    pass


@transaction.atomic
def create_hold(*, user, show_id, seat_ids):
    show = Show.objects.select_related('screen').get(
        pk=show_id,
        is_active=True,
        starts_at__gt=timezone.now()
    )

    seat_ids = sorted(set(int(x) for x in seat_ids))

    if not seat_ids:
        raise SeatUnavailable('Choose at least one seat.')

    seats = list(
        Seat.objects.select_for_update()
        .filter(pk__in=seat_ids, screen=show.screen)
        .order_by('pk')
    )

    if len(seats) != len(seat_ids):
        raise SeatUnavailable('Invalid seat selection.')

    now = timezone.now()

    SeatHold.objects.filter(expires_at__lte=now).delete()

    already_booked = BookingSeat.objects.filter(
        seat__in=seats,
        booking__show=show,
        booking__status='CONFIRMED'
    ).exists()

    active_holds = SeatHold.objects.filter(
        show=show,
        seat__in=seats,
        expires_at__gt=now
    ).exclude(user=user).exists()

    if already_booked or active_holds:
        raise SeatUnavailable(
            'One or more seats are no longer available. '
            'Refresh the seat map.'
        )

    old_bookings = list(
        Booking.objects.filter(
            show=show,
            user=user,
            status='PENDING'
        ).values_list('id', flat=True)
    )

    SeatHold.objects.filter(show=show, user=user).delete()

    Booking.objects.filter(
        pk__in=old_bookings
    ).update(status='EXPIRED')

    total = sum(
        (seat.price for seat in seats),
        Decimal('0.00')
    )

    booking = Booking.objects.create(
        user=user,
        show=show,
        total=total,
        status='PENDING',
        hold_expires_at=now + timedelta(minutes=2)
    )

    try:
        for seat in seats:
            SeatHold.objects.create(
                show=show,
                seat=seat,
                user=user,
                booking=booking,
                expires_at=booking.hold_expires_at
            )

    except IntegrityError as exc:
        raise SeatUnavailable(
            'A selected seat was just reserved by another customer.'
        ) from exc

    return booking


@transaction.atomic
def expire_booking(booking_id):
    booking = Booking.objects.select_for_update().filter(
        pk=booking_id,
        status='PENDING'
    ).first()

    if (
        booking
        and booking.hold_expires_at
        and booking.hold_expires_at <= timezone.now()
    ):
        booking.status = 'EXPIRED'
        booking.save(update_fields=['status'])
        booking.holds.all().delete()
        return True

    return False


def confirm_payment(*, payment, transaction_id):
    late_capture = False

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(
            pk=payment.pk
        )

        booking = Booking.objects.select_for_update().get(
            pk=payment.booking_id
        )

        # Prevent duplicate booking confirmation.
        if (
            payment.status == 'CAPTURED'
            and booking.status == 'CONFIRMED'
        ):
            return booking

        # Handle payment received after seat hold expiration.
        if (
            booking.status != 'PENDING'
            or not booking.hold_expires_at
            or booking.hold_expires_at <= timezone.now()
        ):

            if booking.status == 'PENDING':
                booking.status = 'EXPIRED'
                booking.save(update_fields=['status'])
                booking.holds.all().delete()

            payment.status = 'REFUND_PENDING'
            payment.save(update_fields=['status', 'updated_at'])

            late_capture = True

        else:
            # Get temporarily reserved seats.
            held = list(
                booking.holds.select_related('seat')
            )

            # Mark payment as captured.
            payment.status = 'CAPTURED'
            payment.transaction_id = transaction_id

            payment.save(
                update_fields=[
                    'status',
                    'transaction_id',
                    'updated_at'
                ]
            )

            # Confirm booking.
            booking.status = 'CONFIRMED'
            booking.confirmed_at = timezone.now()

            booking.save(
                update_fields=['status', 'confirmed_at']
            )

            # Convert temporary seat holds into booked seats.
            BookingSeat.objects.bulk_create([
                BookingSeat(
                    booking=booking,
                    seat=hold.seat,
                    price=hold.seat.price
                )
                for hold in held
            ])

            # Remove temporary holds.
            booking.holds.all().delete()

    # Raise after the transaction has committed.
    if late_capture:
        raise SeatUnavailable(
            'Payment was captured after the seat hold expired. '
            'The booking was not confirmed; an administrator must '
            'reconcile or refund this payment.'
        )

    return booking
