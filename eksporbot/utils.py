from rest_framework.views import APIView, exception_handler
from rest_framework.exceptions import AuthenticationFailed, NotAuthenticated
from rest_framework.response import Response
from rest_framework import status
from datetime import datetime
from django.utils.timezone import get_fixed_timezone

class BaseAPIView(APIView):
    jakarta_tz = get_fixed_timezone(7 * 60)

    def api_response(self, status, message, data=None):
        return Response({
            "status": status,
            "message": message,
            "timestamp": datetime.now(self.jakarta_tz).isoformat(),
            "data": data,
        }, status=status)


class CustomExceptionHandler:
    jakarta_tz = get_fixed_timezone(7 * 60)

    @classmethod
    def _api_response(cls, code, message, data=None):
        return Response(
            {
                "status": code,
                "message": message,
                "timestamp": datetime.now(cls.jakarta_tz).isoformat(),
                "data": data,
            },
            status=code,
        )

    @classmethod
    def handle(cls, exc, context):
        response = exception_handler(exc, context)

        if isinstance(exc, (AuthenticationFailed, NotAuthenticated)):
            return cls._api_response(
                status.HTTP_401_UNAUTHORIZED,
                "Please provide valid credentials",
            )

        if response is not None:
            return cls._api_response(
                response.status_code,
                response.status_text,
                response.data,
            )

        return response
    
def custom_exception_handler(exc, context):
    return CustomExceptionHandler.handle(exc, context)
