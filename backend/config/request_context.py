from contextvars import ContextVar
from time import perf_counter
import logging
from uuid import uuid4


request_id_context: ContextVar[str] = ContextVar("request_id", default="-")
logger = logging.getLogger("config.requests")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_context.get()
        return True


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = uuid4().hex
        request.request_id = request_id
        token = request_id_context.set(request_id)
        started_at = perf_counter()
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id
            logger.info(
                "HTTP %s %r status=%s duration_ms=%.1f",
                request.method,
                request.path_info,
                response.status_code,
                (perf_counter() - started_at) * 1000,
            )
            return response
        finally:
            request_id_context.reset(token)
