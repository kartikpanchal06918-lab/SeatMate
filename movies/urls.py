from django.urls import path
from . import views
urlpatterns=[
 path('',views.home,name='home'), path('movies/',views.movie_list,name='movie_list'),
 path('movies/<slug:slug>/',views.movie_detail,name='movie_detail'),
 path('shows/<int:show_id>/seats/',views.show_seats,name='show_seats'),
 path('shows/<int:show_id>/availability/',views.seat_availability,name='seat_availability'),
 path('reviews/<int:movie_id>/',views.submit_review,name='submit_review'),
 path('reviews/report/<int:review_id>/',views.report_review,name='report_review'),
]
