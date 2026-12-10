from django.contrib import admin

from .models import Book, Excerpt, Review

admin.site.register([Book, Review])


@admin.register(Excerpt)
class ExcerptAdmin(admin.ModelAdmin):
    list_display = ('book', 'order', 'content')
    list_filter = ('book',)
