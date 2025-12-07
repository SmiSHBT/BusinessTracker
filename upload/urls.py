from django.urls import path
from . import views

urlpatterns = [
    path('upload/', views.upload_dataset, name='upload'),
    path('datasets/', views.dataset_list, name='dataset_list'),
    path('datasets/<int:dataset_id>/', views.dataset_detail, name='dataset_detail'),
    path('datasets/<int:dataset_id>/delete/', views.dataset_delete, name='dataset_delete'),
    path('datasets/<int:dataset_id>/records/', views.dataset_records, name='dataset_records'),
    path('api/upload/', views.api_upload_dataset, name='api_upload'),
]

