from django.urls import path
from . import views
urlpatterns=[path('chat/',views.chat,name='support_chat'),path('ticket/',views.create_ticket,name='support_ticket')]
