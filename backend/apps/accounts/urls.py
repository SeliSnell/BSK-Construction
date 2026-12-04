from django.urls import path

from .views import (
    ApiTokenBlacklistView,
    ApiTokenObtainPairView,
    ApiTokenRefreshView,
    CurrentUserView,
)

app_name = "accounts"

urlpatterns = [
    path("token/", ApiTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", ApiTokenRefreshView.as_view(), name="token_refresh"),
    path("logout/", ApiTokenBlacklistView.as_view(), name="logout"),
    path("me/", CurrentUserView.as_view(), name="current_user"),
]
