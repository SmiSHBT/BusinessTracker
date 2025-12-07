from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import FileExtensionValidator

User = get_user_model()


class Dataset(models.Model):
    """Metadata for uploaded datasets"""
    name = models.CharField(max_length=255)
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)
    file_size = models.BigIntegerField()  # Size in bytes
    file_type = models.CharField(max_length=10)  # csv, xlsx, xls
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='datasets')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    total_rows = models.IntegerField(default=0)
    valid_rows = models.IntegerField(default=0)
    invalid_rows = models.IntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[
            ('processing', 'Processing'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
        ],
        default='processing'
    )
    
    # Column mapping (stored as JSON string)
    column_mapping = models.TextField(blank=True, help_text='JSON mapping of detected columns')
    
    class Meta:
        db_table = 'datasets'
        indexes = [
            models.Index(fields=['uploaded_by']),
            models.Index(fields=['uploaded_at']),
            models.Index(fields=['status']),
        ]
        ordering = ['-uploaded_at']
    
    def __str__(self):
        return f"{self.name} ({self.file_name})"


class Record(models.Model):
    """Individual business data records"""
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='records')
    date = models.DateField(db_index=True)
    revenue = models.DecimalField(max_digits=15, decimal_places=2)
    orders = models.IntegerField(default=0)
    visitors = models.IntegerField(default=0)
    category = models.CharField(max_length=100, db_index=True, blank=True)
    region = models.CharField(max_length=100, db_index=True, blank=True)
    marketing_channel = models.CharField(max_length=100, db_index=True, blank=True)
    cost = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'records'
        indexes = [
            models.Index(fields=['dataset', 'date']),
            models.Index(fields=['date']),
            models.Index(fields=['category']),
            models.Index(fields=['region']),
            models.Index(fields=['marketing_channel']),
        ]
        ordering = ['-date']
    
    def __str__(self):
        return f"Record {self.id} - {self.date}"
    
    @property
    def profit(self):
        """Calculate profit if cost is available"""
        if self.cost is not None:
            return self.revenue - self.cost
        return None
    
    @property
    def conversion_rate(self):
        """Calculate conversion rate"""
        if self.visitors > 0:
            return (self.orders / self.visitors) * 100
        return 0
    
    @property
    def average_order_value(self):
        """Calculate average order value"""
        if self.orders > 0:
            return self.revenue / self.orders
        return 0


class UploadLog(models.Model):
    """Log entries for upload process"""
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='logs')
    log_type = models.CharField(
        max_length=20,
        choices=[
            ('info', 'Info'),
            ('warning', 'Warning'),
            ('error', 'Error'),
        ]
    )
    message = models.TextField()
    row_number = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'upload_logs'
        indexes = [
            models.Index(fields=['dataset', 'log_type']),
            models.Index(fields=['created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.log_type}: {self.message[:50]}"

