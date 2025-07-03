from django.db import models
from authentication.models import User
import uuid

class APIKey(models.Model): 
    id = models.UUIDField(
        primary_key=True, 
        default=uuid.uuid4, 
        editable=False
    )
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="user_keys"
    )
    
    name = models.CharField(
        max_length=50
    )
    
    key = models.CharField(
        max_length=40, 
        unique=True
    )
    
    active = models.BooleanField(
        default=True
    )
    
    expiry = models.DateTimeField(
        null=True, 
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "user",
                    "name",
                ],
                name="unique_key_name",
            )
        ]

    def __str__(self):
        return f"{self.user.name} ({self.name} - {self.key})"