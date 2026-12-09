from django.urls import path

from . import views

app_name = 'rollingpaper'

urlpatterns = [
    path('users/search/', views.user_search, name='search'),
    path('trees/<str:username>/', views.tree_detail, name='tree'),
    path('trees/<str:username>/draw/', views.draw_book, name='draw'),
    path('trees/<str:username>/write/<int:book_id>/', views.message_create, name='create'),
    # 메시지 상세·수정·삭제는 BE-07에서 추가
]
