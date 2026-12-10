from django.urls import path

from . import views

app_name = 'books'

urlpatterns = [
    path('books/', views.book_list, name='list'),
    path('books/<int:pk>/', views.book_detail, name='detail'),
    path('books/<int:pk>/quotes/', views.quote_recommend, name='quotes'),  # AI 인용 추천 (CR-001)
    path('books/<int:pk>/reviews/new/', views.review_create, name='review_create'),
    path('reviews/<int:pk>/edit/', views.review_update, name='review_update'),
    path('reviews/<int:pk>/delete/', views.review_delete, name='review_delete'),
]
