from typing import Any

from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from config.api.responses import api_response

from .serializers import CurrentUserSerializer


class ApiTokenResponseMixin:
    success_message = "Authentication successful."

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        response = super().post(request, *args, **kwargs)
        response.data = api_response(
            response.data,
            message=self.success_message,
            status_code=response.status_code,
        ).data
        return response


class ApiTokenObtainPairView(ApiTokenResponseMixin, TokenObtainPairView):
    pass


class ApiTokenRefreshView(ApiTokenResponseMixin, TokenRefreshView):
    success_message = "Token refreshed."


class ApiTokenBlacklistView(ApiTokenResponseMixin, TokenBlacklistView):
    success_message = "Logged out successfully."


class CurrentUserView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> Response:
        serializer = CurrentUserSerializer(request.user)
        return api_response(serializer.data, message="Current user.")
