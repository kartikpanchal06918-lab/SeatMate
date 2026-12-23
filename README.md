# SeatMate — Django Movie Booking Platform

SeatMate is an academic Django project for movie discovery, cinema show scheduling, transactional seat reservations, Razorpay checkout, PDF/QR tickets, background email, support chat/voice and staff analytics. The project is organized in the `SeatMate/` folder.

> **Important:** SQLite is for local learning only. PostgreSQL is required for reliable row-level locking under concurrent seat reservations. Use Razorpay test keys until you have completed webhook, failure, cancellation and reconciliation tests. This is a student project starter, not a certified production ticketing service.

## 1. Included features

### Movie catalogue and reviews
- Admin management for movies, genres, languages, cast, theaters, screens, seats and show schedules.
- Movie details include synopsis, age certification, runtime, release date and validated YouTube trailer URLs. Embeds use `youtube-nocookie.com`; arbitrary iframe HTML is not accepted.
- Multiple poster/gallery image uploads through the Movie admin inline.
- Reviews are available only to a user with a confirmed booking whose show has ended. Users can update their own review. Verified viewer badges are derived from booking history.
- Review reporting and moderation queue in Django Admin. Reviews with repeated reports are hidden from public listing pending moderation.
- Similar titles by genre or language, trending titles, recent releases and recommendations based on confirmed bookings and recently viewed titles.

### Discovery
- Search by movie title/description.
- Filters for genre, language, city, theater, minimum rating, release date range, show date and show hour.
- Sort by newest, rating, popularity and lowest ticket price.
- Matching count updates as filters change; results are paginated.

### Seat reservation and payment
- Multi-seat selection with an 8-second availability refresh.
- Seats display available, held, booked and selected states.
- Seat holds expire after 120 seconds. Celery Beat expires abandoned holds; checkout and server endpoints recheck expiry.
- Hold creation and payment confirmation use `transaction.atomic()`, `select_for_update()` and unique constraints. PostgreSQL is needed for real row locks.
- Razorpay order creation, server-side signature verification, server-side payment fetch/amount/order/currency checks, captured-payment webhook verification and idempotent confirmation.
- Failed or cancelled payments release holds. Retry by selecting seats again; a new payment order is created for a new booking attempt.
- A captured payment arriving after the hold expires is not treated as a successful booking; it is marked `REFUND_PENDING` for administrator reconciliation.
- Booking and payment history, transaction references and PDF ticket download.

### Tickets and email
- PDF ticket contains film, cinema, screen, show time, seats, booking reference, payment reference and a signed QR verification URL.
- Staff-only QR verification page.
- Ticket email is queued with Celery and retries up to three times. The booking request does not wait for SMTP delivery.

### Admin analytics
- Staff-only dashboard with custom date filters, gross revenue, booking counts, daily/weekly/monthly/yearly revenue, top movies, top theaters, occupancy estimate, peak booking hours, cancellation/expiry counts, refunded amount and refund-pending count.
- CSV export uses queryset iteration in chunks.
- Aggregations are executed in the database using `Count`, `Sum`, `TruncDate`, `TruncWeek`, `TruncMonth`, `TruncYear` and `ExtractHour`.

### Support
- FAQ chatbot for booking, payment, seats, ticket downloads, refunds and login.
- Browser voice input via Web Speech API and spoken replies via Speech Synthesis. Voice support depends on browser/device and microphone permission.
- Support ticket form and Django Admin queue for unresolved issues.

### 3D visual design
- Dark cinematic navy interface with mint/cyan accents.
- CSS 3D hero ticket, floating shapes, animated orbit, perspective movie cards and hover depth effects.
- Responsive layout and reduced-motion accessibility fallback.

## 2. Windows 11 / VS Code setup (Python 3.11)

Open PowerShell in the extracted `SeatMate` folder. You can run `setup_windows.bat` for the guided first-time setup, or follow the manual commands below:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

If PowerShell blocks activation, run this once in the same terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Create the database tables and administrator:

```powershell
python manage.py makemigrations movies bookings support
python manage.py migrate
python manage.py createsuperuser
```

Add sample data and start the website:

```powershell
python manage.py seed_demo
python manage.py check
python manage.py runserver
```

After setup, run `start_seatmate.bat` for future launches, or activate the environment and run `python manage.py runserver`.

Open:
- Website: `http://127.0.0.1:8000/`
- Admin: `http://127.0.0.1:8000/admin/`
- Chatbot and voice help: `http://127.0.0.1:8000/support/chat/`
- Admin reports: `http://127.0.0.1:8000/booking/report/`

The `seed_demo` command adds 15 sample movies, genres, languages, a Delhi cinema, a screen, seats and upcoming showtimes. It uses `get_or_create` and preserves existing movie records. Re-running it is safe.

## 3. Administrator credentials for the project report

No default admin password is hard-coded into the ZIP. Create the administrator with `createsuperuser` above. After creation, fill the following table in your college report using the credentials you created locally:

| Field | Value to enter in your private report |
|---|---|
| Admin URL | `http://127.0.0.1:8000/admin/` |
| Admin username | Your `createsuperuser` username |
| Admin password | Your locally chosen password — do not commit it to GitHub |
| Admin email | Email entered during `createsuperuser` |

Do not publish a real password in source control or in a publicly shared report. If the evaluator needs access, create a temporary evaluation account and change/delete it after assessment.

## 4. Razorpay test configuration

Create a Razorpay account and use **test mode** credentials. Put these in `.env`:

```env
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_key_secret
RAZORPAY_WEBHOOK_SECRET=your_webhook_secret
```

In Razorpay Dashboard, add the webhook URL:

`https://YOUR-DOMAIN/booking/webhook/razorpay/`

Subscribe to `payment.captured`, `payment.failed` and `payment.authorized`. The webhook secret must match `.env`. For local testing, expose the local server using a secure HTTPS tunnel and configure its public webhook URL. Never use live keys in a student demo. Never commit `.env`.

Payment success is accepted only after server-side signature verification and a server-side fetch confirms the payment belongs to the expected order, amount and INR currency. The webhook validates HMAC-SHA256. Duplicate capture events are idempotent. Late capture after an expired seat hold is flagged `REFUND_PENDING`; reconcile it in the payment provider dashboard and update the payment/booking records after refund.

## 5. Celery, Redis and asynchronous email

Install and start Redis. Keep the Django server running in one terminal. In separate PowerShell terminals:

```powershell
# Worker
.\venv\Scripts\Activate.ps1
celery -A config worker -l info -P solo
```

```powershell
# Scheduler for expiring holds
.\venv\Scripts\Activate.ps1
celery -A config beat -l info
```

The default email backend prints email contents in the terminal. To send real email, configure SMTP variables in `.env` (host, port, username, password, TLS and sender). If Redis/Celery is not running, payment confirmation may succeed but the queued email will not be delivered until the worker is available.

## 6. PostgreSQL for concurrency and 100,000+ bookings

SQLite does not implement PostgreSQL-style row-level `SELECT FOR UPDATE` locks. Use PostgreSQL for realistic concurrent booking tests and deployment.

Set `.env` for PostgreSQL, for example:

```env
DB_ENGINE=django.db.backends.postgresql
DB_NAME=seatmate
DB_USER=postgres
DB_PASSWORD=your_local_password
DB_HOST=127.0.0.1
DB_PORT=5432
```

Install PostgreSQL and create the database `seatmate`, then run:

```powershell
python manage.py migrate
python manage.py seed_demo
```

### Performance design notes
- Booking queries are indexed by `(status, created_at)`, `(show, status)`, `confirmed_at`, and hold expiry.
- Seat holds have a unique `(show, seat)` constraint; booking seats have a unique `(booking, seat)` constraint. These constraints are the final protection against duplicate rows.
- Movie title, release date, show movie/start time, theater city and seat hold expiry are indexed.
- Admin analytics use database-side aggregates rather than loading booking objects into Python. CSV export uses `.iterator(chunk_size=2000)`.
- Use `QuerySet.explain(analyze=True, buffers=True)` on PostgreSQL with representative data to inspect query plans. Record before/after plans and timings in your report. Add composite indexes only when the query plan demonstrates a useful index scan.
- For sustained 100k+ booking volume, schedule daily rollup tables/materialized views for dashboard time series, cache aggregate snapshots, and monitor query latency. The current dashboard keeps the underlying booking aggregation in SQL; validate its plans against your deployment dataset before claiming production-scale benchmarks.

## 7. Important URLs

| URL | Purpose |
|---|---|
| `/` | Home, trending, recent and recommended movies |
| `/movies/` | Search, filters, sort and pagination |
| `/admin/` | Django admin catalogue and booking management |
| `/booking/history/` | User booking/payment history and ticket downloads |
| `/booking/report/` | Staff analytics dashboard |
| `/booking/report/export.csv` | CSV export (date filters supported) |
| `/booking/verify-ticket/?token=...` | Staff-only signed QR ticket verification |
| `/support/chat/` | FAQ chatbot and browser voice assistant |
| `/support/ticket/` | Create a support request |

## 8. Troubleshooting

- `No module named django`: activate `venv` and run `pip install -r requirements.txt`.
- `no such table`: run `python manage.py makemigrations` then `python manage.py migrate`.
- No movies on homepage: run `python manage.py seed_demo` or add movies in Admin.
- No upcoming shows: add a theater, screen, seats and future shows in Admin, or rerun `seed_demo`.
- Razorpay button missing: configure the test keys in `.env`, restart `runserver` and create a new booking.
- Ticket email not sent: check Redis, Celery worker, SMTP settings and worker logs. Console email is the default.
- Voice button unavailable: use a supported browser such as desktop Chrome, allow microphone access and use HTTPS or localhost.
- Seat concurrency test: use PostgreSQL and separate database connections. SQLite is not a valid concurrency proof.

## 9. Test and validation commands

```powershell
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

For a submission, include screenshots of movie details, seat map, checkout in test mode, booking history, admin dashboard, support assistant and a short demo video. Do not include production payment secrets or real user data.
