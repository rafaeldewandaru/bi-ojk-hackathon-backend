from django.urls import path
from .views import RegisterKeyView, DeleteKeyView, FetchKeysView, AskView, PricingView

app_name = 'chatbot'

urlpatterns = [
    path("keys/register/", RegisterKeyView.as_view(), name="register-key"),
    path("keys/delete/", DeleteKeyView.as_view(), name="register-key"),
    path("keys/all/", FetchKeysView.as_view(), name="fetch-keys"),
    path("ask/", AskView.as_view(), name="ask"),
    path("pricing/", PricingView.as_view(), name="pricing"),
]
