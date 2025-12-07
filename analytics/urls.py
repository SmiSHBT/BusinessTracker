from django.urls import path
from . import views

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('api/dashboard/kpis/', views.api_kpis, name='api_kpis'),
    path('api/dashboard/charts/', views.api_charts, name='api_charts'),
]

