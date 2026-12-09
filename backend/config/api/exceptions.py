import logging
from typing import Any

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import exception_handler


logger = logging.getLogger("config.api")


def api_exception_handler(
    exc: Exception,
    context: dict[str, Any],
) -> Response | None:
    response = exception_handler(exc, context)
    if response is None:
        request = context.get("request")
        logger.exception(
            "Unhandled API exception request_id=%s",
            getattr(request, "request_id", "-"),
        )
        return Response(
            {
                "message": "An unexpected server error occurred.",
                "data": None,
                "errors": None,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, ValidationError):
        message = "Validation failed."
        errors = response.data
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else None
        message = str(detail) if detail is not None else "Request failed."
        errors = None

    response.data = {
        "message": message,
        "data": None,
        "errors": errors,
    }
    return response
