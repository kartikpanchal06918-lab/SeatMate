
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


class Genre(models.Model):
    name = models.CharField(max_length=60, unique=True)

    def __str__(self):
        return self.name


class Language(models.Model):
    name = models.CharField(max_length=60, unique=True)

    def __str__(self):
        return self.name


class CastMember(models.Model):
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return self.name


class Movie(models.Model):
    title = models.CharField(max_length=180, db_index=True)
    slug = models.SlugField(unique=True)
    synopsis = models.TextField()
    genres = models.ManyToManyField(Genre, blank=True)
    languages = models.ManyToManyField(Language, blank=True)
    cast = models.ManyToManyField(CastMember, blank=True)

    certification = models.CharField(max_length=12, default='U')
    duration_minutes = models.PositiveSmallIntegerField(default=120)
    release_date = models.DateField(null=True, blank=True, db_index=True)
    trailer_url = models.URLField(blank=True)

    # Existing local poster
    poster = models.ImageField(
        upload_to='movies/posters/',
        blank=True
    )

    # New remote TMDB poster URL
    poster_url = models.URLField(
        blank=True,
        max_length=500
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    views = models.PositiveIntegerField(default=0, db_index=True)

    class Meta:
        ordering = ['-release_date', 'title']
        indexes = [
            models.Index(fields=['is_active', 'release_date']),
            models.Index(fields=['title'])
        ]

    def __str__(self):
        return self.title

    @property
    def average_rating(self):
        agg = self.reviews.filter(
            is_reported=False
        ).aggregate(v=models.Avg('rating'))['v']
        return round(agg or 0, 1)

    @property
    def trailer_embed_url(self):
        import re

        match = re.search(
            r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([A-Za-z0-9_-]{11})',
            self.trailer_url or ''
        )

        return (
            f'https://www.youtube-nocookie.com/embed/{match.group(1)}?rel=0'
            if match else ''
        )


class PosterImage(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='posters'
    )
    image = models.ImageField(upload_to='movies/gallery/')
    caption = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f'{self.movie} poster'


class Theater(models.Model):
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=100, db_index=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.name} - {self.city}'


class Screen(models.Model):
    theater = models.ForeignKey(
        Theater,
        on_delete=models.CASCADE,
        related_name='screens'
    )
    name = models.CharField(max_length=60)
    rows = models.PositiveSmallIntegerField(default=8)
    columns = models.PositiveSmallIntegerField(default=10)

    class Meta:
        unique_together = [('theater', 'name')]

    def __str__(self):
        return f'{self.theater} / {self.name}'


class Seat(models.Model):
    screen = models.ForeignKey(
        Screen,
        on_delete=models.CASCADE,
        related_name='seats'
    )
    row = models.CharField(max_length=3)
    number = models.PositiveSmallIntegerField()
    category = models.CharField(max_length=20, default='REGULAR')
    price = models.DecimalField(max_digits=8, decimal_places=2, default=200)

    class Meta:
        unique_together = [('screen', 'row', 'number')]
        ordering = ['row', 'number']

    def __str__(self):
        return f'{self.row}{self.number}'


class Show(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='shows'
    )
    screen = models.ForeignKey(
        Screen,
        on_delete=models.CASCADE,
        related_name='shows'
    )
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=['movie', 'starts_at']),
            models.Index(fields=['screen', 'starts_at'])
        ]

    def __str__(self):
        return f'{self.movie} - {timezone.localtime(self.starts_at)}'


class Review(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    user = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    body = models.TextField(max_length=1500)
    is_reported = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [('movie', 'user')]
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['movie', 'is_reported', 'created_at'])
        ]

    @property
    def verified_viewer(self):
        return self.user.bookings.filter(
            status='CONFIRMED',
            show__movie=self.movie,
            show__ends_at__lt=timezone.now()
        ).exists()


class ReviewReport(models.Model):
    review = models.ForeignKey(
        Review,
        on_delete=models.CASCADE,
        related_name='reports'
    )
    reported_by = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    reason = models.CharField(max_length=80, default='Inappropriate content')
    details = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['review', 'reported_by'],
                name='one_review_report_per_user'
            )
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f'Report: {self.review_id} by {self.reported_by}'


class MovieView(models.Model):
    user = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='movie_views'
    )
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='recent_views'
    )
    viewed_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'movie'],
                name='one_recent_view_per_user_movie'
            )
        ]
        indexes = [
            models.Index(fields=['user', '-viewed_at'])
        ]

    def __str__(self):
        return f'{self.user} viewed {self.movie}'
