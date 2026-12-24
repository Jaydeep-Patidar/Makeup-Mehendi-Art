from django.urls import path
from . import views

app_name = 'booking'

urlpatterns = [
    path('', views.booking_create_view, name='create'),
    path('availability/', views.public_availability_api, name='availability'),
    path('data/', views.public_availability_api, name='data_compat'),
    path('confirmation/<str:reference>/', views.booking_confirmation_view, name='confirmation'),
]
