from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework import status, permissions, serializers
from .models import *
from eksporbot.utils import BaseAPIView
from django.utils import timezone

class LoginView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"email", "password"}
    
    def post(self, request):
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        try:    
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
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        try:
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
                status.HTTP_400_BAD_REQUEST, 
                f"Token refresh failed: {str(e)}"
            )
            

class RegisterView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"email", "name", "password"}
    
    class RegisterUserSerializer(serializers.Serializer):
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
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        try:    
            serializer = self.RegisterUserSerializer(data=request.data)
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


class SaldoView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Get current user saldo"""
        user = request.user
        
        try:
            data = {
                "user_id": user.id,
                "email": user.email,
                "current_saldo": user.saldo,
            }
            
            return self.api_response(
                status.HTTP_200_OK,
                "Saldo retrieved successfully",
                data
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to get saldo: {str(e)}"
            )


class TopUpSaldoView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]
    expected = {"amount"}
    
    def post(self, request):
        """Top up user saldo"""
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        try:
            amount = int(request.data.get("amount", 0))
            
            if amount <= 0:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    "Amount must be greater than 0"
                )
                
            user = request.user
            old_saldo = user.saldo
            user.saldo += amount
            user.save(update_fields=['saldo'])
            
            data = {
                "user_id": user.id,
                "email": user.email,
                "old_saldo": old_saldo,
                "top_up_amount": amount,
                "new_saldo": user.saldo,
            }
            
            return self.api_response(
                status.HTTP_200_OK,
                f"Successfully topped up {amount}. New saldo: {user.saldo}",
                data
            )
            
        except ValueError:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                "Invalid amount format. Amount must be a number."
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to top up saldo: {str(e)}"
            )

