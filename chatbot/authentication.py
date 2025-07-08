# from rest_framework import authentication, exceptions, status
# from .models import APIKey
# from django.shortcuts import get_object_or_404

# class APIKeyAuth(authentication.BaseAuthentication):
#     keyword = "X-API-Key"

#     def authenticate(self, request):
#         key = request.headers.get(self.keyword)
#         if not key:
#             return None

#         try:
#             APIKey.objects.get_object_or_404(key=key, active=True)
#             return (None, None)
            
#         except Exception as e:
#             # return self.api_response(
#             #     status.HTTP_400_BAD_REQUEST, 
#             #     "Invalid API key"
#             # )
#             raise exceptions.AuthenticationFailed("Invalid API key")
