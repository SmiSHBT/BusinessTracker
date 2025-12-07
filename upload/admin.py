from django.contrib import admin
from .models import Dataset, Record, UploadLog


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ('name', 'file_name', 'uploaded_by', 'uploaded_at', 'total_rows', 'valid_rows', 'status')
    list_filter = ('status', 'file_type', 'uploaded_at')
    search_fields = ('name', 'file_name')
    readonly_fields = ('uploaded_at', 'file_path', 'file_size', 'column_mapping')
    date_hierarchy = 'uploaded_at'


@admin.register(Record)
class RecordAdmin(admin.ModelAdmin):
    list_display = ('dataset', 'date', 'revenue', 'orders', 'visitors', 'category', 'region')
    list_filter = ('dataset', 'date', 'category', 'region', 'marketing_channel')
    search_fields = ('category', 'region', 'marketing_channel')
    date_hierarchy = 'date'
    readonly_fields = ('created_at',)


@admin.register(UploadLog)
class UploadLogAdmin(admin.ModelAdmin):
    list_display = ('dataset', 'log_type', 'message', 'row_number', 'created_at')
    list_filter = ('log_type', 'created_at')
    search_fields = ('message',)
    readonly_fields = ('created_at',)
    date_hierarchy = 'created_at'

