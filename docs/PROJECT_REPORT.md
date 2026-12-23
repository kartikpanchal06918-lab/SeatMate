# SeatMate — Project Report Notes

## Project overview
SeatMate is a Django-based cinema discovery and ticket booking system. It provides movie catalogue administration, discovery filters, temporary seat holds, payment processing, PDF/QR ticketing, support and business analytics.

## Technology stack
- Python 3.11+
- Django 5.2
- SQLite for local demonstration; PostgreSQL for concurrent booking and deployment
- Razorpay Checkout and webhook verification
- Celery + Redis for scheduled seat expiry and asynchronous email
- ReportLab + qrcode for ticket generation
- Bootstrap 5, custom CSS 3D transforms and browser Web Speech APIs

## Modules
1. Movie catalogue: Movie, Genre, Language, CastMember, PosterImage, Theater, Screen, Seat, Show and Review.
2. Discovery: title/description search, genre, language, city, theater, rating, release date, show date/time, sorting and pagination.
3. Booking: multi-seat selection, two-minute SeatHold, transaction-safe booking, unique constraints and availability refresh.
4. Payment: Razorpay order, server-side verification, webhook, failure/cancel handling, retry and idempotent confirmation.
5. Ticket: PDF with booking and payment references plus signed QR verification URL.
6. Email: Celery task with retries.
7. Admin: revenue periods, booking counts, occupancy estimate, top titles/theaters, hourly peak, cancellation/refund status and CSV export.
8. Support: FAQ chatbot, speech-to-text, text-to-speech and support ticket management.

## Administrator access record
Create the admin account locally with `python manage.py createsuperuser`. Fill this section only in the private report copy supplied to the evaluator.

- Admin URL: `http://127.0.0.1:8000/admin/`
- Username: ______________________________
- Email: __________________________________
- Password: _______________________________ (private copy only; never commit to repository)

## Database consistency and concurrency
Seat reservation is wrapped in `transaction.atomic()`. The service locks selected Seat rows using `select_for_update()` and inserts SeatHold rows under a unique `(show, seat)` constraint. BookingSeat also has a unique `(booking, seat)` constraint. Payment confirmation locks Payment and Booking rows, then writes confirmed seats in the same transaction. The provider callback and webhook share idempotent confirmation logic.

SQLite is not suitable to prove row-level concurrent locking. Run simultaneous request tests against PostgreSQL with separate connections before claiming concurrency correctness in a production environment.

## Query and index optimization
The dashboard uses database-side `Count`, `Sum`, date truncation and hour extraction. CSV export streams with `.iterator(chunk_size=2000)`. Indexes support booking status/date, show/movie/start time, title, theater city and hold expiry. For 100,000+ bookings, capture PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` plans for dashboard and history queries, then document measured timings and any indexes added. Use daily rollups/materialized views if dashboard aggregation becomes expensive.

## Configuration that must be supplied by the evaluator/deployer
- Django secret key and allowed hosts
- PostgreSQL database credentials for concurrent deployment
- Razorpay test/live credentials and webhook secret
- Redis service and Celery worker/scheduler
- SMTP credentials for actual email delivery
- HTTPS domain and `SITE_URL`

## Known operational boundaries
- Razorpay refunds are not automatically initiated by this academic project. Late captured payments are marked `REFUND_PENDING` for manual provider reconciliation. After the refund is confirmed in Razorpay, an authorized admin can use the Payment admin action to mark the payment and booking as refunded.
- Email delivery requires Redis/Celery and configured SMTP. The default development email backend prints to console.
- Browser voice assistant depends on Web Speech API support and microphone permissions.
- Occupancy uses configured screen rows × columns as the seat capacity. Ensure every screen's configured capacity matches its actual seat inventory.
- The seeded movie records are demo catalogue entries; verify show dates and licensing/availability before any public commercial deployment.
