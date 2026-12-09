from django.urls import path

from . import views

app_name = 'rollingpaper'

urlpatterns = [
    path('users/search/', views.user_search, name='search'),
    path('trees/<str:username>/', views.tree_detail, name='tree'),
    path('trees/<str:username>/draw/', views.draw_book, name='draw'),
    path('trees/<str:username>/write/<int:book_id>/', views.message_create, name='create'),
    path('messages/<int:pk>/', views.message_detail, name='detail'),
    path('messages/<int:pk>/edit/', views.message_update, name='update'),
    path('messages/<int:pk>/delete/', views.message_delete, name='delete'),
]
