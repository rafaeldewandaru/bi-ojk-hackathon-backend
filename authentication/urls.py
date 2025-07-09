from django.urls import path
from .views import RegisterView, LoginView, RefreshView, SaldoView, TopUpSaldoView, ProfileView

app_name = 'auth'

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", RefreshView.as_view(), name="refresh"),
    path("saldo/", SaldoView.as_view(), name="saldo"),
    path("saldo/topup/", TopUpSaldoView.as_view(), name="topup-saldo"),
    path("profile/", ProfileView.as_view(), name="profile"),
]
