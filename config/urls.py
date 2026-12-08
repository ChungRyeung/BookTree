from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('', include('rollingpaper.urls')),  # users/, trees/, messages/
    path('', include('books.urls')),         # books/, reviews/
    path('attendance/', include('attendance.urls')),
    path('', include('shop.urls')),          # shop/, decorate/
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
