from django.contrib import admin

from .models import Attendance, PointLog

admin.site.register([Attendance, PointLog])
