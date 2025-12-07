from django.urls import path
from . import views

urlpatterns = [
    path('reports/', views.report_list, name='report_list'),
    path('reports/generate/', views.generate_report, name='generate_report'),
    path('reports/<int:report_id>/download/', views.download_report, name='download_report'),
    path('reports/<int:report_id>/delete/', views.delete_report, name='delete_report'),
]

