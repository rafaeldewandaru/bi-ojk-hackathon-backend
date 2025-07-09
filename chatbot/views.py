from rest_framework import status, permissions, serializers, exceptions
from rest_framework.exceptions import NotFound, AuthenticationFailed
import mimetypes, requests, json
from rest_framework import status
from .models import *
from eksporbot.utils import BaseAPIView
from django.utils import timezone
from django.db import IntegrityError, transaction
from dateutil.relativedelta import relativedelta
from django.conf import settings

from django.utils.crypto import get_random_string

CHATBOT_WEBHOOK_URL = settings.CHATBOT_WEBHOOK_URL 

def _generate_key() -> str:
    return get_random_string(length=40)

def _generate_expiry():
    return timezone.now() + relativedelta(months=6)

def _check_key(key):
    if key is None:
        raise NotFound

    if not APIKey.objects.filter(key=key, active=True).exists():
        raise AuthenticationFailed
        
def _get_user_from_api_key(key):
    """Get user object from API key"""
    try:
        api_key_obj = APIKey.objects.get(key=key, active=True)
        return api_key_obj.user
    except APIKey.DoesNotExist:
        raise AuthenticationFailed
        
def _check_saldo(user, amount=2000):
    """Check if user has sufficient saldo"""
    if user.saldo < amount:
        return False, f"Saldo tidak mencukupi. Saldo Anda: {user.saldo}, diperlukan: {amount}"
    return True, "Saldo mencukupi"
    
def _deduct_saldo(user, amount=2000):
    """Deduct saldo from user"""
    user.saldo -= amount
    user.save(update_fields=['saldo'])
    return f"Saldo berhasil dipotong {amount}. Sisa saldo: {user.saldo}"

def _validate_file_types(files):
    """
    Validasi tipe file yang diupload.
    Hanya menerima PNG, JPG, JPEG, dan PDF.
    """
    ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.pdf'}
    ALLOWED_MIME_TYPES = {
        'image/png', 
        'image/jpeg', 
        'image/jpg', 
        'application/pdf'
    }
    
    for file_obj in files:
        file_name = file_obj.name.lower()
        file_extension = None
        if '.' in file_name:
            file_extension = '.' + file_name.split('.')[-1]
        
            content_type = file_obj.content_type or mimetypes.guess_type(file_obj.name)[0]
        
        if file_extension not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_MIME_TYPES:
            return False, f"File '{file_obj.name}' memiliki tipe yang tidak didukung"
    
    return True, None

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
            exclude = ("active","user")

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
            
class AskView(BaseAPIView):
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        raw_key = request.headers.get("X-API-Key")
        
        if not request.content_type.startswith("multipart/form-data"):
            return self.api_response(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                "Only multipart/form-data is supported",
            )
        
        try:
            _check_key(raw_key)
            user = _get_user_from_api_key(raw_key)
        
            saldo_sufficient, saldo_message = _check_saldo(user)
            if not saldo_sufficient:
                return self.api_response(
                    status.HTTP_402_PAYMENT_REQUIRED,
                    saldo_message
                )
            
            file_type = "text"
            
            if request.FILES:
                uploaded_files = list(request.FILES.values())
                is_valid, error_message = _validate_file_types(uploaded_files)
                if not is_valid:
                    return self.api_response(
                        status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                        f"{error_message}. Tipe file yang didukung: PNG, JPG, JPEG, PDF"
                    )
                
                first_file = uploaded_files[0]
                file_extension = None
                if '.' in first_file.name:
                    file_extension = first_file.name.lower().split('.')[-1]
                
                if file_extension in ['png', 'jpg', 'jpeg']:
                    file_type = "image"
                elif file_extension == 'pdf':
                    file_type = "pdf"
                else:
                    content_type = first_file.content_type or ""
                    if content_type.startswith('image/'):
                        file_type = "image"
                    elif content_type == 'application/pdf':
                        file_type = "pdf"
                
            form_fields = {
                k: v
                for k, v in request.data.items()
                if k not in request.FILES
            }
            
            form_fields['file_type'] = file_type
            
            files = [
                (
                    field_name,
                    (
                        file_obj.name,
                        file_obj,
                        file_obj.content_type
                        or mimetypes.guess_type(file_obj.name)[0]
                        or "application/octet-stream",
                    ),
                )
                for field_name, file_obj in request.FILES.items()
            ]
            print(CHATBOT_WEBHOOK_URL)
            
            upstream = requests.post(
                CHATBOT_WEBHOOK_URL,
                data=form_fields,
                files=files,
                timeout=30,
            )
            
            webhook_success = False
            saldo_info = "Saldo tidak dipotong karena workflow error"
            
            try:
                response = upstream.json()
                
                if upstream.status_code in range(200, 300):
                    if isinstance(response, dict):
                        if not any(error_key in str(response).lower() for error_key in ['error', 'failed', 'invalid', 'not registered']):
                            webhook_success = True
                    else:
                        webhook_success = True
                        
                if webhook_success:
                    saldo_info = _deduct_saldo(user)
                else:
                    saldo_info = f"Saldo tidak dipotong karena N8N error: {response}"
                    
            except (ValueError, json.JSONDecodeError) as e:
                response = {"error": f"Invalid response from N8N: {str(e)}"}
                saldo_info = f"Saldo tidak dipotong karena response tidak valid: {str(e)}"
            
            data = {
                "response": response,
                "saldo_info": saldo_info,
                "webhook_success": webhook_success
            }
            
            return self.api_response(
                status.HTTP_200_OK, 
                "Success",
                data
            )
            
        except NotFound:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST, 
                "Missing API Key"
            )
            
        except AuthenticationFailed:
            return self.api_response(
                status.HTTP_401_UNAUTHORIZED, 
                "API Key Invalid"
            )
        
        except requests.Timeout:
            return self.api_response(
                status.HTTP_504_GATEWAY_TIMEOUT, 
                "Chatbot timed out. Saldo tidak dipotong."
            )
            
        except requests.RequestException as e:
            return self.api_response(
                status.HTTP_502_BAD_GATEWAY, 
                f"Chatbot error: {e}. Saldo tidak dipotong."
            )
            
        except ValueError as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR, 
                f"Internal server error: {e}"
            )