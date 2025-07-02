from django.urls import path
from .views import RegisterKeyView

app_name = 'chatbot'

urlpatterns = [
    path("keys/register/", RegisterKeyView.as_view(), name="register-key"),
]
