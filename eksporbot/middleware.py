from django.http import Http404, HttpResponse
from django.conf import settings
from django.contrib.auth import authenticate
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
import base64


class SwaggerAccessMiddleware:
    """
    Middleware to control access to Swagger documentation.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Check if request is for Swagger/API docs
        swagger_paths = ['/api/docs/', '/api/redoc/', '/api/schema/']
        
        if any(request.path.startswith(path) for path in swagger_paths):
            # Check if Swagger is enabled
            if not getattr(settings, 'ENABLE_SWAGGER', True):
                raise Http404("API documentation is not available.")
            
            # Check if authentication is required for Swagger
            if getattr(settings, 'SWAGGER_REQUIRE_AUTH', False):
                if not self._is_authenticated(request):
                    return self._request_authentication()
        
        response = self.get_response(request)
        return response
    
    def _is_authenticated(self, request):
        """Check if user is authenticated for Swagger access."""
        # Check for Django session authentication
        if request.user.is_authenticated and request.user.is_staff:
            return True
        
        # Check for basic authentication
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')
        if auth_header.startswith('Basic '):
            try:
                encoded_credentials = auth_header.split(' ')[1]
                decoded_credentials = base64.b64decode(encoded_credentials).decode('utf-8')
                username, password = decoded_credentials.split(':', 1)
                
                # You can customize this to use environment variables
                swagger_username = getattr(settings, 'SWAGGER_USERNAME', 'admin')
                swagger_password = getattr(settings, 'SWAGGER_PASSWORD', 'swagger123')
                
                if username == swagger_username and password == swagger_password:
                    return True
            except (ValueError, UnicodeDecodeError):
                pass
        
        return False
    
    def _request_authentication(self):
        """Return HTTP 401 with authentication request."""
        response = HttpResponse(
            'Authentication required for API documentation.',
            status=401
        )
        response['WWW-Authenticate'] = 'Basic realm="Swagger API Documentation"'
        return response 