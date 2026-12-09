from typing import Any

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from config.api.responses import api_response

from apps.organizations.models import Organization
from apps.projects.models import Project

from .models import Role
from .serializers import CurrentUserSerializer, UserRegistrationSerializer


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
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "login"


class ApiTokenRefreshView(ApiTokenResponseMixin, TokenRefreshView):
    success_message = "Token refreshed."
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "token_refresh"


class ApiTokenBlacklistView(ApiTokenResponseMixin, TokenBlacklistView):
    success_message = "Logged out successfully."


class CurrentUserView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request: Request) -> Response:
        serializer = CurrentUserSerializer(request.user)
        return api_response(serializer.data, message="Current user.")


class RegistrationOptionsView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request: Request) -> Response:
        if not settings.ALLOW_PUBLIC_SIGNUP:
            return api_response(
                {"enabled": False, "organizations": [], "projects": [], "roles": []},
                message="Self-registration is not enabled.",
            )

        organizations = Organization.objects.filter(is_active=True).values(
            "id", "code", "name"
        )
        projects = Project.objects.filter(
            organization__is_active=True, is_active=True
        ).values("id", "organization_id", "code", "name")
        roles = Role.objects.filter(is_active=True).exclude(
            code="super-administrator"
        ).values("code", "name", "description")
        return api_response(
            {
                "enabled": True,
                "organizations": list(organizations),
                "projects": list(projects),
                "roles": list(roles),
            },
            message="Available registration options.",
        )


class UserRegistrationView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "registration"

    def post(self, request: Request) -> Response:
        if not settings.ALLOW_PUBLIC_SIGNUP:
            return api_response(
                None,
                message="Self-registration is not enabled.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        serializer = UserRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return api_response(
            CurrentUserSerializer(user).data,
            message="Account created. You can now sign in.",
            status_code=status.HTTP_201_CREATED,
        )
