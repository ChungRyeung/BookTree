from django.contrib import admin

from .models import Book, Review

admin.site.register([Book, Review])
