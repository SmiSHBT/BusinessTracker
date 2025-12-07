from django.contrib import admin
from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ('name', 'report_type', 'generated_by', 'generated_at')
    list_filter = ('report_type', 'generated_at')
    search_fields = ('name',)
    readonly_fields = ('generated_at',)
    date_hierarchy = 'generated_at'

