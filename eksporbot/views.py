from django.http import JsonResponse
from django.db import connection
from django.utils import timezone
import os

def health_check(request):
    """
    Health check endpoint untuk monitoring deployment
    """
    try:
        # Check database connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            
        # Get basic system info
        health_data = {
            "status": "healthy",
            "timestamp": timezone.now().isoformat(),
            "database": "connected",
            "environment": os.environ.get("DJANGO_ENV", "production"),
            "debug": os.environ.get("DEBUG", "False").lower() == "true",
        }
        
        return JsonResponse(health_data, status=200)
        
    except Exception as e:
        error_data = {
            "status": "unhealthy",
            "timestamp": timezone.now().isoformat(),
            "error": str(e),
            "database": "disconnected"
        }
        
        return JsonResponse(error_data, status=503) 