from django.urls import path

from . import views

app_name = 'attendance'

urlpatterns = [
    path('', views.attendance_calendar, name='calendar'),
]
