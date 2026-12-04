from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from config.api.exceptions import api_exception_handler
from config.api.pagination import StandardResultsSetPagination
from config.api.responses import api_response


class ApiResponseTests(SimpleTestCase):
    def test_api_response_uses_standard_success_envelope(self):
        response = api_response(
            {"id": 7},
            message="Project created.",
            status_code=201,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.data,
            {
                "message": "Project created.",
                "data": {"id": 7},
                "errors": None,
            },
        )

    def test_validation_error_uses_standard_error_envelope(self):
        request = APIRequestFactory().post("/api/projects/")
        response = api_exception_handler(
            ValidationError({"name": ["This field is required."]}),
            {"request": request},
        )

        self.assertIsNotNone(response)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data,
            {
                "message": "Validation failed.",
                "data": None,
                "errors": {"name": ["This field is required."]},
            },
        )

    def test_paginated_response_keeps_metadata_inside_data(self):
        request = Request(APIRequestFactory().get("/api/projects/"))
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(list(range(25)), request)
        response = paginator.get_paginated_response(page)

        self.assertEqual(response.data["message"], "Request successful.")
        self.assertIsNone(response.data["errors"])
        self.assertEqual(response.data["data"]["count"], 25)
        self.assertEqual(len(response.data["data"]["results"]), 20)
        self.assertIsNotNone(response.data["data"]["next"])
        self.assertIsNone(response.data["data"]["previous"])
