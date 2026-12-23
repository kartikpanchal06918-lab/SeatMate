from django.contrib import admin
from .models import Genre, Language, CastMember, Movie, PosterImage, Theater, Screen, Seat, Show, Review, ReviewReport, MovieView

class PosterInline(admin.TabularInline):
    model = PosterImage
    extra = 1

@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ('title','certification','release_date','duration_minutes','is_active')
    list_filter = ('is_active','certification','genres','languages')
    search_fields = ('title','synopsis','cast__name')
    prepopulated_fields = {'slug':('title',)}
    filter_horizontal = ('genres','languages','cast')
    inlines = [PosterInline]

@admin.register(Show)
class ShowAdmin(admin.ModelAdmin):
    list_display=('movie','screen','starts_at','ends_at','is_active')
    list_filter=('is_active','screen__theater__city','starts_at')
    search_fields=('movie__title','screen__theater__name')
    date_hierarchy='starts_at'

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display=('movie','user','rating','is_reported','created_at')
    list_filter=('is_reported','rating','created_at')
    search_fields=('movie__title','user__username','body')

@admin.register(ReviewReport)
class ReviewReportAdmin(admin.ModelAdmin):
    list_display=('review','reported_by','reason','created_at')
    list_filter=('reason','created_at')
    search_fields=('review__body','reported_by__username','details')

admin.site.register([Genre,Language,CastMember,Theater,Screen,Seat,PosterImage,MovieView])
