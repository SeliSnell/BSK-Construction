from typing import Any

from rest_framework import status
from rest_framework.response import Response


def api_response(
    data: Any = None,
    message: str = "Request successful.",
    status_code: int = status.HTTP_200_OK,
) -> Response:
    return Response(
        {
            "message": message,
            "data": data,
            "errors": None,
        },
        status=status_code,
    )
