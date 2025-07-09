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


class PricingSetting(models.Model):
    """
    Model untuk menyimpan konfigurasi harga request chatbot secara dinamis.
    Hanya boleh ada satu setting aktif pada satu waktu.
    """
    id = models.UUIDField(
        primary_key=True, 
        default=uuid.uuid4, 
        editable=False
    )
    
    request_price = models.DecimalField(
        max_digits=10, 
        decimal_places=0,
        default=2000,
        help_text="Harga per request dalam rupiah"
    )
    
    description = models.TextField(
        max_length=200,
        blank=True,
        help_text="Deskripsi atau alasan perubahan harga"
    )
    
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="pricing_updates",
        help_text="Admin yang melakukan update"
    )
    
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-updated_at']
        verbose_name = "Pengaturan Harga"
        verbose_name_plural = "Pengaturan Harga"
    
    def __str__(self):
        return f"Harga Request: Rp {self.request_price}"
    
    @classmethod
    def get_current_price(cls):
        """
        Mendapatkan harga request saat ini.
        Jika belum ada setting, return default 2000.
        """
        try:
            setting = cls.objects.first()
            return int(setting.request_price) if setting else 2000
        except cls.DoesNotExist:
            return 2000
    
    def save(self, *args, **kwargs):
        """
        Override save untuk memastikan hanya ada satu setting aktif.
        Hapus setting lama ketika membuat yang baru.
        """
        # Hapus setting lama jika ada
        if not self.pk:
            PricingSetting.objects.all().delete()
        
        # Validasi harga minimum
        if self.request_price < 0:
            raise ValueError("Harga tidak boleh negatif")
        
        super().save(*args, **kwargs)