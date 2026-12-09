from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('signup/', views.signup, name='signup'),
    # Django 기본 LoginView/LogoutView를 그대로 쓴다.
    # LoginView는 이미 login_not_required가 붙어 있다.
    path('login/', auth_views.LoginView.as_view(redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),  # POST만 허용 (NFR-09)
    path('mypage/', views.mypage, name='mypage'),
]
