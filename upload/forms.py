from django import forms
from django.core.validators import FileExtensionValidator
from django.conf import settings


class DatasetUploadForm(forms.Form):
    """Form for uploading datasets"""
    name = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Dataset name (optional)'
        }),
        help_text='Leave blank to use filename'
    )
    file = forms.FileField(
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.csv,.xlsx,.xls'
        }),
        validators=[FileExtensionValidator(allowed_extensions=['csv', 'xlsx', 'xls'])],
        help_text='Supported formats: CSV, XLSX, XLS (Max size: 50MB)'
    )
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            if file.size > settings.MAX_UPLOAD_SIZE:
                raise forms.ValidationError(
                    f'File size exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE / 1024 / 1024}MB'
                )
        return file

