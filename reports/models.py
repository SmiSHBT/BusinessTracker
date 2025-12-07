from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import FileExtensionValidator

User = get_user_model()


class Report(models.Model):
    """Generated reports metadata"""
    REPORT_TYPE_CHOICES = [
        ('pdf', 'PDF'),
        ('csv', 'CSV'),
        ('excel', 'Excel'),
    ]
    
    name = models.CharField(max_length=255)
    report_type = models.CharField(max_length=10, choices=REPORT_TYPE_CHOICES)
    file_path = models.CharField(max_length=500, blank=True)
    generated_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reports')
    generated_at = models.DateTimeField(auto_now_add=True)
    
    # Report parameters (stored as JSON)
    parameters = models.TextField(help_text='JSON string of report filters and settings')
    
    class Meta:
        db_table = 'reports'
        indexes = [
            models.Index(fields=['generated_by']),
            models.Index(fields=['generated_at']),
            models.Index(fields=['report_type']),
        ]
        ordering = ['-generated_at']
    
    def __str__(self):
        return f"{self.name} ({self.get_report_type_display()})"

