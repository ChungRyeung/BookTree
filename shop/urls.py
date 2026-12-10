from django.urls import path

from . import views

app_name = 'shop'

urlpatterns = [
    path('shop/', views.item_list, name='list'),
    path('shop/<int:item_id>/buy/', views.item_buy, name='buy'),
    path('decorate/', views.decorate, name='decorate'),
]
