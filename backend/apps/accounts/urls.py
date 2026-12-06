from django.urls import path

from .views import (
    ApiTokenBlacklistView,
    ApiTokenObtainPairView,
    ApiTokenRefreshView,
    CurrentUserView,
    RegistrationOptionsView,
    UserRegistrationView,
)

app_name = "accounts"

urlpatterns = [
    path("signup-options/", RegistrationOptionsView.as_view(), name="signup_options"),
    path("register/", UserRegistrationView.as_view(), name="register"),
    path("token/", ApiTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", ApiTokenRefreshView.as_view(), name="token_refresh"),
    path("logout/", ApiTokenBlacklistView.as_view(), name="logout"),
    path("me/", CurrentUserView.as_view(), name="current_user"),
]
