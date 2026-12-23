from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from core.views import signup
urlpatterns = [path('admin/',admin.site.urls),path('',include('movies.urls')),path('booking/',include('bookings.urls')),path('support/',include('support.urls')),path('accounts/',include('django.contrib.auth.urls')),path('accounts/signup/',signup,name='signup')]
if settings.DEBUG: urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
