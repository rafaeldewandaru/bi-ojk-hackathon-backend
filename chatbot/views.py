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
from drf_spectacular.utils import extend_schema, OpenApiExample, OpenApiResponse, OpenApiParameter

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
        
def _check_saldo(user, amount=None):
    """Check if user has sufficient saldo using dynamic pricing"""
    if amount is None:
        amount = PricingSetting.get_current_price()
    
    if user.saldo < amount:
        return False, f"Saldo tidak mencukupi. Saldo Anda: {user.saldo}, diperlukan: {amount}"
    return True, "Saldo mencukupi"
    
def _deduct_saldo(user, amount=None):
    """Deduct saldo from user using dynamic pricing"""
    if amount is None:
        amount = PricingSetting.get_current_price()
        
    user.saldo -= amount
    user.save(update_fields=['saldo'])
    return f"Saldo berhasil dipotong {amount}. Sisa saldo: {user.saldo}"

def _validate_file_types(files):
    """
    Validasi tipe file yang diupload.
    Hanya menerima PNG, JPG, JPEG, dan PDF.
    Untuk PDF: maksimal 5MB dan maksimal 15 halaman.
    Jika terjadi error, kembalikan pesan error yang jelas.
    """
    try:
        import PyPDF2
    except ImportError:
        return False, "PyPDF2 belum terinstall di environment. Install dengan 'pip install PyPDF2'"
    ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.pdf'}
    ALLOWED_MIME_TYPES = {
        'image/png', 
        'image/jpeg', 
        'image/jpg', 
        'application/pdf'
    }
    MAX_PDF_SIZE = 5 * 1024 * 1024  # 5MB
    MAX_PDF_PAGES = 15

    for file_obj in files:
        file_name = file_obj.name.lower()
        file_extension = None
        if '.' in file_name:
            file_extension = '.' + file_name.split('.')[-1]
            content_type = file_obj.content_type or mimetypes.guess_type(file_obj.name)[0]
        else:
            content_type = file_obj.content_type or mimetypes.guess_type(file_obj.name)[0]

        if file_extension not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_MIME_TYPES:
            return False, f"File '{file_obj.name}' memiliki tipe yang tidak didukung"

        if file_extension == '.pdf' or content_type == 'application/pdf':
            # Cek ukuran file
            try:
                file_size = getattr(file_obj, 'size', None)
                if file_size is None:
                    # Try to get size by seeking to end and back
                    pos = file_obj.tell()
                    file_obj.seek(0, 2)
                    file_size = file_obj.tell()
                    file_obj.seek(pos)
                if file_size > MAX_PDF_SIZE:
                    return False, f"File PDF '{file_obj.name}' melebihi ukuran maksimum 5MB"
            except Exception as e:
                return False, f"Gagal membaca ukuran file PDF '{file_obj.name}': {str(e)}"
            # Cek jumlah halaman PDF
            try:
                file_obj.seek(0)
                pdf_reader = PyPDF2.PdfReader(file_obj)
                num_pages = len(pdf_reader.pages)
                if num_pages > MAX_PDF_PAGES:
                    return False, f"File PDF '{file_obj.name}' memiliki {num_pages} halaman, melebihi batas maksimum 15 halaman"
            except Exception as e:
                return False, f"File PDF '{file_obj.name}' tidak dapat dibaca: {str(e)}"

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
            
    @extend_schema(
        summary="Create API Key",
        description="Create a new API key for accessing chatbot services. Requires JWT authentication.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string', 'maxLength': 50, 'example': 'My Bot Key'}
                },
                'required': ['name']
            }
        },
        examples=[
            OpenApiExample(
                name="Create API Key Request",
                value={
                    "name": "My Bot Key"
                }
            )
        ],
        responses={
            201: OpenApiResponse(
                description="API key created successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 201,
                            "message": "Key registered",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "id": "123e4567-e89b-12d3-a456-426614174000",
                                "key": "eAD5P3Nf8RWRnoxWhuUv44ObdKDny1TAx3fxI6r6",
                                "name": "My Bot Key",
                                "active": True,
                                "expiry": "2025-07-09T15:30:00+07:00",
                                "created_at": "2025-01-09T15:30:00+07:00"
                            }
                        }
                    )
                ]
            ),
            400: OpenApiResponse(description="Invalid request fields"),
            401: OpenApiResponse(description="Authentication required"),
            500: OpenApiResponse(description="Failed to register key (e.g., duplicate name)")
        },
        tags=["API Key Management"]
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

    @extend_schema(
        summary="List User API Keys",
        description="Retrieve all active API keys for the authenticated user. Requires JWT authentication.",
        responses={
            200: OpenApiResponse(
                description="API keys retrieved successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response with Keys",
                        value={
                            "status": 200,
                            "message": "Key(s) retrieved",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": [
                                {
                                    "id": "123e4567-e89b-12d3-a456-426614174000",
                                    "key": "eAD5P3Nf8RWRnoxWhuUv44ObdKDny1TAx3fxI6r6",
                                    "name": "My Bot Key",
                                    "expiry": "2025-07-09T15:30:00+07:00",
                                    "created_at": "2025-01-09T15:30:00+07:00"
                                }
                            ]
                        }
                    ),
                    OpenApiExample(
                        name="No Keys Response",
                        value={
                            "status": 200,
                            "message": "No key registered",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Authentication required"),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["API Key Management"]
    )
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
    
    @extend_schema(
        summary="Delete API Key",
        description="Deactivate an API key by name. Requires JWT authentication.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string', 'example': 'My Bot Key'}
                },
                'required': ['name']
            }
        },
        examples=[
            OpenApiExample(
                name="Delete API Key Request",
                value={
                    "name": "My Bot Key"
                }
            )
        ],
        responses={
            201: OpenApiResponse(
                description="API key deleted successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 201,
                            "message": "Key My Bot Key deleted",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            400: OpenApiResponse(description="Invalid request fields"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="API key not found"),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["API Key Management"]
    )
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
    
    @extend_schema(
        summary="Chatbot Query",
        description="Send a question to the EksporBot AI chatbot. Supports text questions and file uploads (PNG, JPG, JPEG, PDF). Price per request is configurable by admin (default: 2000 saldo). Saldo is only deducted if N8N webhook returns a successful response.",
        parameters=[
            OpenApiParameter(
                name='X-API-Key',
                type=str,
                location=OpenApiParameter.HEADER,
                required=True,
                description='API key for authentication',
                examples=[
                    OpenApiExample(
                        name="API Key Example",
                        value="eAD5P3Nf8RWRnoxWhuUv44ObdKDny1TAx3fxI6r6"
                    )
                ]
            )
        ],
        request={
            'multipart/form-data': {
                'type': 'object',
                'properties': {
                    'question': {
                        'type': 'string',
                        'description': 'The question to ask the chatbot',
                        'example': 'Apa itu ekspor barang?'
                    },
                    'file': {
                        'type': 'string',
                        'format': 'binary',
                        'description': 'Optional file upload (PNG, JPG, JPEG, PDF only)'
                    },
                    'user_id': {
                        'type': 'integer',
                        'description': 'User ID (optional, for tracking purposes)',
                        'example': 123
                    }
                },
                'required': ['question']
            }
        },
        examples=[
            OpenApiExample(
                name="Text Only Query",
                description="Simple text question without file",
                value={
                    "question": "Apa itu ekspor barang?"
                }
            ),
            OpenApiExample(
                name="Query with Image",
                description="Question with image file",
                value={
                    "question": "Analisis dokumen ini",
                    "file": "document.png"
                }
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Request processed successfully",
                examples=[
                    OpenApiExample(
                        name="Successful N8N Response",
                        description="N8N webhook returned successful response, saldo deducted",
                        value={
                            "status": 200,
                            "message": "Success",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "response": {
                                    "answer": "Ekspor adalah kegiatan mengirim barang atau jasa dari dalam negeri ke luar negeri...",
                                    "file_type_processed": "text"
                                },
                                "saldo_info": "Saldo berhasil dipotong 2000. Sisa saldo: 8000",
                                "webhook_success": True
                            }
                        }
                    ),
                    OpenApiExample(
                        name="N8N Error Response",
                        description="N8N webhook returned error, saldo protected",
                        value={
                            "status": 200,
                            "message": "Success",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "response": {
                                    "code": 404,
                                    "message": "The requested webhook is not registered.",
                                    "hint": "Click the 'Execute workflow' button on the canvas"
                                },
                                "saldo_info": "Saldo tidak dipotong karena N8N error: {'code': 404, 'message': 'The requested webhook is not registered.'}",
                                "webhook_success": False
                            }
                        }
                    )
                ]
            ),
            400: OpenApiResponse(
                description="Missing API key",
                examples=[
                    OpenApiExample(
                        name="Missing API Key",
                        value={
                            "status": 400,
                            "message": "Missing API Key",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            401: OpenApiResponse(
                description="Invalid API key",
                examples=[
                    OpenApiExample(
                        name="Invalid API Key",
                        value={
                            "status": 401,
                            "message": "API Key Invalid",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            402: OpenApiResponse(
                description="Insufficient saldo",
                examples=[
                    OpenApiExample(
                        name="Insufficient Saldo",
                        value={
                            "status": 402,
                            "message": "Saldo tidak mencukupi. Saldo Anda: 1000, diperlukan: 2000",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            415: OpenApiResponse(
                description="Unsupported media type",
                examples=[
                    OpenApiExample(
                        name="Invalid File Type",
                        value={
                            "status": 415,
                            "message": "File 'document.txt' memiliki tipe yang tidak didukung. Tipe file yang didukung: PNG, JPG, JPEG, PDF",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    ),
                    OpenApiExample(
                        name="Wrong Content Type",
                        value={
                            "status": 415,
                            "message": "Only multipart/form-data is supported",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            502: OpenApiResponse(
                description="Chatbot service error",
                examples=[
                    OpenApiExample(
                        name="Chatbot Error",
                        value={
                            "status": 502,
                            "message": "Chatbot error: Connection refused. Saldo tidak dipotong.",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            504: OpenApiResponse(
                description="Chatbot timeout",
                examples=[
                    OpenApiExample(
                        name="Chatbot Timeout",
                        value={
                            "status": 504,
                            "message": "Chatbot timed out. Saldo tidak dipotong.",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            )
        },
        tags=["Chatbot"]
    )
    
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

            # Set user_id otomatis dari user API key
            form_fields['user_id'] = user.id
            
            # Reset file pointer for all uploaded files before forwarding to n8n webhook
            for file_obj in request.FILES.values():
                try:
                    file_obj.seek(0)
                except Exception:
                    pass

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
            
            # Validate webhook URL before making request
            if not CHATBOT_WEBHOOK_URL:
                return self.api_response(
                    status.HTTP_502_BAD_GATEWAY,
                    "Chatbot service not configured. Saldo tidak dipotong."
                )
            
            upstream = requests.post(
                CHATBOT_WEBHOOK_URL,
                data=form_fields,
                files=files,
                timeout=120,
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


class PricingView(BaseAPIView):
    """View to get current pricing (public) and set pricing (admin only)"""
    permission_classes = [permissions.AllowAny]  # GET is public, POST checks admin
    
    @extend_schema(
        summary="Get Current Request Pricing",
        description="Retrieve the current price per chatbot request. No authentication required.",
        responses={
            200: OpenApiResponse(
                description="Current pricing retrieved successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Current pricing retrieved",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "current_price": 2000,
                                "description": "Harga standar per request",
                                "last_updated": "2025-01-09T10:00:00+07:00",
                                "updated_by": "admin@example.com"
                            }
                        }
                    )
                ]
            ),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["Pricing Management"]
    )
    def get(self, request):
        """Get current pricing (public endpoint)"""
        try:
            current_price = PricingSetting.get_current_price()
            
            # Get additional info if pricing setting exists
            pricing_setting = PricingSetting.objects.first()
            
            data = {
                "current_price": current_price,
                "description": pricing_setting.description if pricing_setting else "Harga default",
                "last_updated": timezone.localtime(pricing_setting.updated_at) if pricing_setting else None,
                "updated_by": pricing_setting.updated_by.email if pricing_setting and pricing_setting.updated_by else None
            }
            
            return self.api_response(
                status.HTTP_200_OK,
                "Current pricing retrieved",
                data
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to get pricing: {str(e)}"
            )

    expected = {"request_price", "description"}
    
    @extend_schema(
        summary="Set Request Pricing (Admin Only)",
        description="Update the price per chatbot request. Requires admin privileges (is_staff=True). Input validation ensures price is positive integer.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'request_price': {
                        'type': 'integer', 
                        'minimum': 1,
                        'maximum': 1000000,
                        'example': 3000,
                        'description': 'New price per request in rupiah'
                    },
                    'description': {
                        'type': 'string',
                        'maxLength': 200,
                        'example': 'Kenaikan harga karena inflasi',
                        'description': 'Optional description for the price change'
                    }
                },
                'required': ['request_price']
            }
        },
        examples=[
            OpenApiExample(
                name="Set New Pricing",
                value={
                    "request_price": 3000,
                    "description": "Kenaikan harga karena inflasi"
                }
            )
        ],
        responses={
            200: OpenApiResponse(
                description="Pricing updated successfully",
                examples=[
                    OpenApiExample(
                        name="Success Response",
                        value={
                            "status": 200,
                            "message": "Pricing updated successfully",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": {
                                "old_price": 2000,
                                "new_price": 3000,
                                "description": "Kenaikan harga karena inflasi",
                                "updated_by": "admin@example.com",
                                "updated_at": "2025-01-09T15:30:00+07:00"
                            }
                        }
                    )
                ]
            ),
            400: OpenApiResponse(
                description="Invalid request fields or validation error",
                examples=[
                    OpenApiExample(
                        name="Invalid Price",
                        value={
                            "status": 400,
                            "message": "Harga harus berupa angka positif antara 1 dan 1.000.000",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(
                description="Admin privileges required",
                examples=[
                    OpenApiExample(
                        name="Not Admin",
                        value={
                            "status": 403,
                            "message": "Hanya admin yang dapat mengubah pricing",
                            "timestamp": "2025-01-09T15:30:00+07:00",
                            "data": None
                        }
                    )
                ]
            ),
            500: OpenApiResponse(description="Internal server error")
        },
        tags=["Pricing Management"]
    )
    def post(self, request):
        """Set new pricing (admin only)"""
        # Check authentication
        if not request.user.is_authenticated:
            return self.api_response(
                status.HTTP_401_UNAUTHORIZED,
                "Authentication required"
            )
        
        # Check admin privileges
        if not request.user.is_staff:
            return self.api_response(
                status.HTTP_403_FORBIDDEN,
                "Hanya admin yang dapat mengubah pricing"
            )
        
        # Validate request fields
        unexpected = set(request.data.keys()) - self.expected
        if unexpected:
            return self.api_response(
                status.HTTP_400_BAD_REQUEST,
                f"Invalid request fields: {', '.join(unexpected)}",
            )
        
        try:
            # Input validation
            request_price = request.data.get("request_price")
            description = request.data.get("description", "")
            
            # Validate price
            if not request_price:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    "request_price is required"
                )
            
            try:
                price_int = int(request_price)
                if price_int <= 0:
                    raise ValueError("Price must be positive")
                if price_int > 1000000:
                    raise ValueError("Price too high")
            except (ValueError, TypeError):
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    "Harga harus berupa angka positif antara 1 dan 1.000.000"
                )
            
            # Validate description length
            if len(description) > 200:
                return self.api_response(
                    status.HTTP_400_BAD_REQUEST,
                    "Description tidak boleh lebih dari 200 karakter"
                )
            
            # Get old price for comparison
            old_price = PricingSetting.get_current_price()
            
            # Create new pricing setting
            with transaction.atomic():
                pricing_setting = PricingSetting.objects.create(
                    request_price=price_int,
                    description=description,
                    updated_by=request.user
                )
            
            data = {
                "old_price": old_price,
                "new_price": int(pricing_setting.request_price),
                "description": pricing_setting.description,
                "updated_by": pricing_setting.updated_by.email,
                "updated_at": timezone.localtime(pricing_setting.updated_at)
            }
            
            return self.api_response(
                status.HTTP_200_OK,
                "Pricing updated successfully",
                data
            )
            
        except Exception as e:
            return self.api_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                f"Failed to update pricing: {str(e)}"
            )