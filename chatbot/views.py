from rest_framework import status, permissions, serializers, exceptions
from .models import *
from eksporbot.utils import BaseAPIView
from django.utils import timezone
from django.db import IntegrityError, transaction
from dateutil.relativedelta import relativedelta

from django.utils.crypto import get_random_string

def _generate_key() -> str:
    return get_random_string(length=40)

def _generate_expiry():
    return timezone.now() + relativedelta(months=6)

class RegisterKeyView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]
    expected = {"name"}
    
    class RegisterKeySerializer(serializers.Serializer):
        name = serializers.CharField(max_length=50)

        def create(self, validated_data):
            user = self.context["request"].user
            return APIKey.objects.create(
                user=user,
                name=validated_data.get("name"),
                key=_generate_key(), 
                expiry=_generate_expiry()
            )
            
    def post(self, request):
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        try:    
            with transaction.atomic():
                serializer = self.RegisterKeySerializer(data=request.data, context={"request": request})
                serializer.is_valid(raise_exception=True)
                key: APIKey = serializer.save()
                
            data = {
                "id": key.id,
                "key": key.key,
                "name": key.name,
                "active": key.active,
                "expiry": key.expiry,
                "created_at": timezone.localtime(key.created_at)
            }
        
            return self.api_response(
                status.HTTP_201_CREATED, 
                "Key registered", 
                data
            )
                 
        except IntegrityError as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to register new key: {str(e)}",
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST, 
                f"Failed to register new key: {str(e)}"
            )
            
class FetchKeysView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    class KeySerializer(serializers.ModelSerializer):
        class Meta:
            model = APIKey
            exclude = ("active",)

    def get(self, request):
        user = request.user

        try:
            keys = APIKey.objects.filter(user=user, active=True)
            serializer = self.KeySerializer(keys, many=True)

            if not serializer.data:
                return self.api_response(
                    status.HTTP_200_OK,
                    "No key registered",
                )

            return self.api_response(
                status.HTTP_200_OK,
                "Key(s) retrieved",
                serializer.data,
            )

        except Exception as e:
            return self.api_response(
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                message=str(e),
            )

class DeleteKeyView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]
    expected = {"name"}
            
    def post(self, request):
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
            
        name = request.data.get("name")
            
        try:    
            with transaction.atomic():
                key = (
                    APIKey.objects.select_for_update()
                    .get(user=request.user, name=name, active=True)
                )
                
                key.active = False
                key.save(update_fields=["active"])
                
                return self.api_response(
                    status.HTTP_201_CREATED, 
                    f"Key {key.name} deleted",
                )
                    
        except APIKey.DoesNotExist:
            return self.api_response(
                status.HTTP_404_NOT_FOUND,
                f"Failed to delete key: Key does not exist",
            )
                 
        except IntegrityError as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to delete key: {str(e)}",
            )