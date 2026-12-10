from django.urls import path

from . import views

app_name = 'books'

urlpatterns = [
    path('books/', views.book_list, name='list'),
    path('books/<int:pk>/', views.book_detail, name='detail'),
    path('books/<int:pk>/quotes/', views.quote_recommend, name='quotes'),  # AI 인용 추천 (CR-001)
    # 리뷰 작성·수정·삭제는 BE-09에서 추가
]
