from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework import status, permissions, serializers
from .models import *
from eksporbot.utils import BaseAPIView
from django.utils import timezone
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse
from rest_framework_simplejwt.tokens import RefreshToken, AccessToken

class LoginView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    expected = {"email", "password"}
    
    @extend_schema(
        summary="User Login",
        description="Authenticate user and return JWT tokens",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'email': {'type': 'string', 'format': 'email', 'example': 'user@example.com'},
                    'password': {'type': 'string', 'example': 'password123'}
                },
                'required': ['email', 'password']
            }
        },
        examples=[
            OpenApiExample(
                name="Login Request Example",
                value={
                    "email": "user@example.com",
                    "password": "password123"
                }
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Login successful",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Login successful",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
                                "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
                            }
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Invalid credentials"),
            400: OpenApiResponse(description="Invalid request fields")
        },
        tags=["Authentication"]
    )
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
            user = User.objects.get(email=request.data["email"])
            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])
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
    
    @extend_schema(
        summary="Refresh Access Token",
        description="Refresh the access token using a valid refresh token",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'refresh': {'type': 'string', 'example': 'eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...'}
                },
                'required': ['refresh']
            }
        },
        examples=[
            OpenApiExample(
                name="Refresh Token Request",
                value={
                    "refresh": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
                }
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Token refreshed successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Token refreshed",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "access": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
                            }
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Invalid or expired refresh token"),
            400: OpenApiResponse(description="Invalid request fields")
        },
        tags=["Authentication"]
    )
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

    @extend_schema(
        summary="User Registration",
        description="Register a new user account with email, name, and password. New users start with 0 saldo.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'email': {'type': 'string', 'format': 'email', 'example': 'newuser@example.com'},
                    'name': {'type': 'string', 'example': 'John Doe'},
                    'password': {'type': 'string', 'example': 'securepassword123'}
                },
                'required': ['email', 'name', 'password']
            }
        },
        examples=[
            OpenApiExample(
                name="Registration Request",
                value={
                    "email": "newuser@example.com",
                    "name": "John Doe",
                    "password": "securepassword123"
                }
            )
        ],
        responses={
            201: OpenApiResponse(
                description="Account created successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 201,
                            "message": "Account created",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "id": "a5a3a034-64bc-49ea-8eba-23d02bb9af04",
                                "email": "newuser@example.com",
                                "name": "John Doe",
                                "date_joined": "2025-01-09T15:30:00+07:00"
                            }
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Failed to register user (e.g., email already exists)"),
            400: OpenApiResponse(description="Invalid request fields")
        },
        tags=["Authentication"]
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
    
    @extend_schema(
        summary="Get User Saldo",
        description="Retrieve current user's saldo (balance). Requires JWT authentication.",
        responses={
            200: OpenApiResponse(
                description="Saldo retrieved successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Saldo retrieved successfully",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "user_id": "a5a3a034-64bc-49ea-8eba-23d02bb9af04",
                                "email": "user@example.com",
                                "current_saldo": 10000.0
                            }
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Authentication required"),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["Saldo Management"]
    )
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
    
    @extend_schema(
        summary="Top Up User Saldo",
        description="Add amount to user's saldo (balance). Requires JWT authentication.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'amount': {'type': 'integer', 'minimum': 1, 'example': 10000}
                },
                'required': ['amount']
            }
        },
        examples=[
            OpenApiExample(
                name="Top Up Request",
                value={
                    "amount": 10000
                }
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Saldo topped up successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Successfully topped up 10000. New saldo: 20000",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "user_id": "a5a3a034-64bc-49ea-8eba-23d02bb9af04",
                                "email": "user@example.com",
                                "old_saldo": 10000,
                                "top_up_amount": 10000,
                                "new_saldo": 20000
                            }
                        }
                    )
                ]
            ),
            400: OpenApiResponse(description="Invalid amount or request fields"),
            401: OpenApiResponse(description="Authentication required"),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["Saldo Management"]
    )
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


class ProfileView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        summary="Get User Profile",
        description="Retrieve the authenticated user's profile, including name, email, saldo, and other useful fields.",
        responses={
            200: OpenApiResponse(
                description="Profile retrieved successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Profile retrieved",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "name": "Nama User",
                                "email": "user@email.com",
                                "saldo": 10000,
                                "date_joined": "2025-01-01T10:00:00+07:00",
                                "last_login": "2025-07-09T15:00:00+07:00",
                                "is_staff": False
                            }
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Authentication required")
        },
        tags=["Authentication"]
    )
    def get(self, request):
        user = request.user
        # Safely handle None values and decimal saldo
        date_joined = timezone.localtime(user.date_joined).isoformat() if user.date_joined else None
        last_login = timezone.localtime(user.last_login).isoformat() if user.last_login else None
        saldo = int(user.saldo) if user.saldo is not None else 0
        data = {
            "name": user.name,
            "email": user.email,
            "saldo": saldo,
            "date_joined": date_joined,
            "last_login": last_login,
            "is_staff": user.is_staff,
        }
        return self.api_response(
            status.HTTP_200_OK,
            "Profile retrieved",
            data
        )

