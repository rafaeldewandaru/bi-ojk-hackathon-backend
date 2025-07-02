from rest_framework import status, permissions, serializers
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
                f"Failed to register new key:: {str(e)}",
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST, 
                f"Failed to register new key: {str(e)}"
            )
    
        
        
    