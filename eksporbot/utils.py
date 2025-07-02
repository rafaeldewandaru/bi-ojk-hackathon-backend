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