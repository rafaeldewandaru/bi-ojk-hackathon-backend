from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework import status, permissions, serializers
from .models import *
from eksporbot.utils import BaseAPIView

class LoginView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"email", "password"}
    
    def post(self, request):
        try:
            unexpected = set(request.data.keys()) - self.expected
            if unexpected:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    f"Invalid request fields: {', '.join(unexpected)}",
                )
                
            serializer = TokenObtainPairSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            return self.api_response(
                status.HTTP_200_OK, 
                "Login successful", 
                serializer.validated_data
            )
        
        except Exception as e:
            return self.api_response(
                status.HTTP_401_UNAUTHORIZED, 
                f"Login failed: {str(e)}"
            )
            
            
class RefreshView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"refresh"}
    
    def post(self, request):
        try:
            unexpected = set(request.data.keys()) - self.expected
            if unexpected:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    f"Invalid request fields: {', '.join(unexpected)}",
                )
                
            serializer = TokenRefreshSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            return self.api_response(
                status.HTTP_200_OK,
                "Token refreshed",
                serializer.validated_data
            )
            
        except (TokenError, InvalidToken) as e:
            return self.api_response(
                status.HTTP_401_UNAUTHORIZED,
                f"Token error: {str(e)}"
            )
        
        except Exception as e:
            return self.api_response(
                status.HTTP_400_UNAUTHORIZED, 
                f"Token refresh failed: {str(e)}"
            )
            

class RegisterView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"email", "name", "password"}
    
    class RegisterSerializer(serializers.Serializer):
        email = serializers.EmailField()
        password = serializers.CharField()
        name = serializers.CharField()

        def create(self, validated_data):
            return User.objects.create_user(
                email=validated_data.get("email"),
                password=validated_data.get("password"),
                name=validated_data.get("name"),
            )

    def post(self, request):
        try:
            unexpected = set(request.data.keys()) - self.expected
            if unexpected:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    f"Invalid request fields: {', '.join(unexpected)}",
                )
                
            serializer = self.RegisterSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            user = serializer.save()

            data = {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "date_joined": timezone.localtime(user.date_joined),
            }
        
            return self.api_response(
                status.HTTP_201_CREATED, 
                "Account created", 
                data
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_401_UNAUTHORIZED, 
                f"Failed to register user: {str(e)}"
            )

