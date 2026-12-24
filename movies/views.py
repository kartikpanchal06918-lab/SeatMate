
from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Count, Avg, Min, F
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST

from .models import (
    Movie,
    Genre,
    Language,
    Show,
    Review,
    Theater,
    ReviewReport,
    MovieView,
)


def home(request):
    movies = (
        Movie.objects.filter(is_active=True)
        .annotate(
            avg_rating=Avg(
                'reviews__rating',
                filter=Q(reviews__is_reported=False)
            )
        )
        .prefetch_related('genres', 'languages')[:12]
    )

    trending = (
        Movie.objects.filter(is_active=True)
        .annotate(
            bookings_count=Count(
                'shows__bookings',
                filter=Q(shows__bookings__status='CONFIRMED')
            )
        )
        .order_by('-bookings_count', '-views')[:6]
    )

    recent = (
        Movie.objects.filter(is_active=True)
        .order_by('-release_date')[:6]
    )

    recommended = []

    if request.user.is_authenticated:
        watched_genres = Movie.objects.filter(
            Q(
                shows__bookings__user=request.user,
                shows__bookings__status='CONFIRMED'
            )
            | Q(recent_views__user=request.user)
        ).values_list('genres__id', flat=True)

        seen = Movie.objects.filter(
            Q(
                shows__bookings__user=request.user,
                shows__bookings__status='CONFIRMED'
            )
            | Q(recent_views__user=request.user)
        )

        recommended = list(
            Movie.objects.filter(
                is_active=True,
                genres__id__in=watched_genres
            )
            .exclude(pk__in=seen.values('pk'))
            .distinct()[:6]
        )

    return render(
        request,
        'movies/home.html',
        {
            'movies': movies,
            'trending': trending,
            'recent': recent,
            'recommended': recommended,
        }
    )


def movie_list(request):
    qs = Movie.objects.filter(is_active=True).annotate(
        avg_rating=Avg(
            'reviews__rating',
            filter=Q(reviews__is_reported=False)
        ),
        lowest_price=Min(
            'shows__screen__seats__price',
            filter=Q(
                shows__is_active=True,
                shows__starts_at__gte=timezone.now()
            )
        )
    )

    q = request.GET.get('q', '').strip()
    genre = request.GET.get('genre')
    language = request.GET.get('language')
    city = request.GET.get('city', '').strip()
    rating = request.GET.get('rating')
    sort = request.GET.get('sort', 'newest')

    theater = request.GET.get('theater', '').strip()
    release_from = request.GET.get('release_from')
    release_to = request.GET.get('release_to')
    show_date = request.GET.get('show_date')
    show_time = request.GET.get('show_time')

    if q:
        qs = qs.filter(
            Q(title__icontains=q) |
            Q(synopsis__icontains=q)
        )

    if genre:
        qs = qs.filter(genres__id=genre)

    if language:
        qs = qs.filter(languages__id=language)

    if city:
        qs = qs.filter(
            shows__screen__theater__city__icontains=city,
            shows__starts_at__gte=timezone.now()
        )

    if theater:
        qs = qs.filter(
            shows__screen__theater__name__icontains=theater,
            shows__starts_at__gte=timezone.now()
        )

    if rating:
        qs = qs.filter(avg_rating__gte=rating)

    if release_from:
        qs = qs.filter(release_date__gte=release_from)

    if release_to:
        qs = qs.filter(release_date__lte=release_to)

    if show_date:
        qs = qs.filter(
            shows__starts_at__date=show_date,
            shows__starts_at__gte=timezone.now()
        )

    if show_time:
        try:
            hour = int(show_time.split(':')[0])
            qs = qs.filter(
                shows__starts_at__hour=hour,
                shows__starts_at__gte=timezone.now()
            )
        except (ValueError, IndexError):
            pass

    ordering = {
        'newest': '-release_date',
        'rating': '-avg_rating',
        'popularity': '-views',
        'price': 'lowest_price',
    }.get(sort, '-release_date')

    qs = qs.distinct().order_by(ordering, 'title')

    # Count-only AJAX request
    if (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
        and request.GET.get('count_only') == '1'
    ):
        return JsonResponse({'count': qs.count()})

    # Pagination
    page = Paginator(
        qs.prefetch_related('genres', 'languages'),
        12
    ).get_page(request.GET.get('page'))

    count = page.paginator.count

    return render(
        request,
        'movies/list.html',
        {
            'page_obj': page,
            'genres': Genre.objects.all(),
            'languages': Language.objects.all(),
            'count': count,
            'theaters': Theater.objects.filter(
                is_active=True
            ).order_by('city', 'name'),
        }
    )


def movie_detail(request, slug):
    movie = get_object_or_404(
        Movie.objects.prefetch_related(
            'genres',
            'languages',
            'cast',
            'posters'
        ),
        slug=slug,
        is_active=True
    )

    Movie.objects.filter(pk=movie.pk).update(
        views=F('views') + 1
    )

    if request.user.is_authenticated:
        MovieView.objects.update_or_create(
            user=request.user,
            movie=movie,
            defaults={'viewed_at': timezone.now()}
        )

    similar = (
        Movie.objects.filter(is_active=True)
        .filter(
            Q(genres__in=movie.genres.all()) |
            Q(languages__in=movie.languages.all())
        )
        .exclude(pk=movie.pk)
        .distinct()[:6]
    )

    shows = (
        movie.shows.filter(
            is_active=True,
            starts_at__gte=timezone.now()
        )
        .select_related('screen__theater')
        .order_by('starts_at')
    )

    reviews = (
        movie.reviews.filter(is_reported=False)
        .select_related('user')
        .prefetch_related('reports')[:20]
    )

    user_review = (
        movie.reviews.filter(user=request.user).first()
        if request.user.is_authenticated
        else None
    )

    return render(
        request,
        'movies/detail.html',
        {
            'movie': movie,
            'similar': similar,
            'shows': shows,
            'reviews': reviews,
            'user_review': user_review,
        }
    )


@login_required
@require_POST
def submit_review(request, movie_id):
    movie = get_object_or_404(Movie, pk=movie_id)

    eligible = request.user.bookings.filter(
        status='CONFIRMED',
        show__movie=movie,
        show__ends_at__lt=timezone.now()
    ).exists()

    if not eligible:
        messages.error(
            request,
            'A verified completed booking is required to review this movie.'
        )
        return redirect('movie_detail', slug=movie.slug)

    try:
        rating = int(request.POST.get('rating', 5))
    except ValueError:
        rating = 0

    body = request.POST.get('body', '').strip()

    if rating not in range(1, 6) or not body:
        messages.error(
            request,
            'Choose a rating from 1 to 5 and write a review.'
        )
    else:
        Review.objects.update_or_create(
            movie=movie,
            user=request.user,
            defaults={
                'rating': rating,
                'body': body,
                'is_reported': False,
            }
        )

        messages.success(
            request,
            'Your review was saved. You can edit it by submitting again.'
        )

    return redirect('movie_detail', slug=movie.slug)


@login_required
@require_POST
def report_review(request, review_id):
    review = get_object_or_404(
        Review.objects.select_related('movie'),
        pk=review_id
    )

    if review.user_id == request.user.id:
        messages.error(
            request,
            'You cannot report your own review.'
        )
    else:
        ReviewReport.objects.get_or_create(
            review=review,
            reported_by=request.user,
            defaults={
                'reason': request.POST.get(
                    'reason',
                    'Inappropriate content'
                ),
                'details': request.POST.get('details', '')[:500],
            }
        )

        if review.reports.count() >= 3:
            review.is_reported = True
            review.save(update_fields=['is_reported'])

        messages.success(
            request,
            'Report submitted for moderator review.'
        )

    return redirect('movie_detail', slug=review.movie.slug)


@login_required
def show_seats(request, show_id):
    show = get_object_or_404(
        Show.objects.select_related(
            'screen__theater',
            'movie'
        ),
        pk=show_id,
        is_active=True
    )

    from bookings.models import BookingSeat, SeatHold

    booked = set(
        BookingSeat.objects.filter(
            booking__show=show,
            booking__status='CONFIRMED'
        ).values_list('seat_id', flat=True)
    )

    active_holds = SeatHold.objects.filter(
        show=show,
        expires_at__gt=timezone.now()
    )

    my_hold_ids = set(
        active_holds.filter(
            user=request.user
        ).values_list('seat_id', flat=True)
    )

    held = set(
        active_holds.exclude(
            user=request.user
        ).values_list('seat_id', flat=True)
    )

    return render(
        request,
        'bookings/seats.html',
        {
            'show': show,
            'seats': show.screen.seats.all(),
            'booked_ids': booked,
            'held_ids': held,
            'my_hold_ids': my_hold_ids,
        }
    )


def seat_availability(request, show_id):
    show = get_object_or_404(
        Show,
        pk=show_id,
        is_active=True
    )

    from bookings.models import BookingSeat, SeatHold

    booked = list(
        BookingSeat.objects.filter(
            booking__show=show,
            booking__status='CONFIRMED'
        ).values_list('seat_id', flat=True)
    )

    held = list(
        SeatHold.objects.filter(
            show=show,
            expires_at__gt=timezone.now()
        ).values_list('seat_id', flat=True)
    )

    return JsonResponse(
        {
            'booked': booked,
            'held': held,
            'server_time': timezone.now().isoformat(),
        }
    )
