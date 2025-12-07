from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from datetime import datetime, timedelta
from decimal import Decimal
from upload.models import Record, Dataset


@login_required
def dashboard(request):
    """Main dashboard page"""
    return render(request, 'analytics/dashboard.html')


@login_required
def api_kpis(request):
    """API endpoint for KPI data"""
    # Get filters from request
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    category = request.GET.get('category')
    region = request.GET.get('region')
    channel = request.GET.get('channel')
    
    # Build query
    records = Record.objects.all()
    
    # Filter by user role
    if not request.user.is_administrator():
        user_datasets = Dataset.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
        records = records.filter(dataset_id__in=user_datasets)
    
    # Apply filters
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            records = records.filter(date__gte=date_from_obj)
        except:
            pass
    
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            records = records.filter(date__lte=date_to_obj)
        except:
            pass
    
    if category:
        records = records.filter(category=category)
    if region:
        records = records.filter(region=region)
    if channel:
        records = records.filter(marketing_channel=channel)
    
    # Calculate KPIs
    total_revenue = records.aggregate(Sum('revenue'))['revenue__sum'] or Decimal('0')
    total_orders = records.aggregate(Sum('orders'))['orders__sum'] or 0
    total_visitors = records.aggregate(Sum('visitors'))['visitors__sum'] or 0
    
    # Average order value
    avg_order_value = Decimal('0')
    if total_orders > 0:
        avg_order_value = total_revenue / Decimal(str(total_orders))
    
    # Conversion rate
    conversion_rate = Decimal('0')
    if total_visitors > 0:
        conversion_rate = (Decimal(str(total_orders)) / Decimal(str(total_visitors))) * Decimal('100')
    
    # Profit (if cost data available)
    total_cost = records.aggregate(Sum('cost'))['cost__sum']
    profit = None
    if total_cost is not None:
        profit = total_revenue - total_cost
    
    return JsonResponse({
        'total_revenue': float(total_revenue),
        'total_orders': total_orders,
        'total_visitors': total_visitors,
        'average_order_value': float(avg_order_value),
        'conversion_rate': float(conversion_rate),
        'profit': float(profit) if profit is not None else None,
    })


@login_required
def api_charts(request):
    """API endpoint for chart data"""
    # Get filters
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    category = request.GET.get('category')
    region = request.GET.get('region')
    channel = request.GET.get('channel')
    chart_type = request.GET.get('type', 'revenue')  # revenue, orders, visitors, category, region, channel
    
    # Build query
    records = Record.objects.all()
    
    # Filter by user role
    if not request.user.is_administrator():
        user_datasets = Dataset.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
        records = records.filter(dataset_id__in=user_datasets)
    
    # Apply filters
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            records = records.filter(date__gte=date_from_obj)
        except:
            pass
    
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            records = records.filter(date__lte=date_to_obj)
        except:
            pass
    
    if category:
        records = records.filter(category=category)
    if region:
        records = records.filter(region=region)
    if channel:
        records = records.filter(marketing_channel=channel)
    
    # Generate chart data based on type
    if chart_type == 'revenue':
        data = records.values('date').annotate(
            value=Sum('revenue')
        ).order_by('date')
        return JsonResponse({
            'labels': [str(d['date']) for d in data],
            'data': [float(d['value']) for d in data],
        })
    
    elif chart_type == 'orders':
        data = records.values('date').annotate(
            value=Sum('orders')
        ).order_by('date')
        return JsonResponse({
            'labels': [str(d['date']) for d in data],
            'data': [d['value'] for d in data],
        })
    
    elif chart_type == 'visitors':
        data = records.values('date').annotate(
            value=Sum('visitors')
        ).order_by('date')
        return JsonResponse({
            'labels': [str(d['date']) for d in data],
            'data': [d['value'] for d in data],
        })
    
    elif chart_type == 'category':
        data = records.values('category').annotate(
            value=Sum('revenue')
        ).order_by('-value')[:10]
        return JsonResponse({
            'labels': [d['category'] or 'Uncategorized' for d in data],
            'data': [float(d['value']) for d in data],
        })
    
    elif chart_type == 'region':
        data = records.values('region').annotate(
            value=Sum('revenue')
        ).order_by('-value')[:10]
        return JsonResponse({
            'labels': [d['region'] or 'Unknown' for d in data],
            'data': [float(d['value']) for d in data],
        })
    
    elif chart_type == 'channel':
        data = records.values('marketing_channel').annotate(
            value=Sum('revenue')
        ).order_by('-value')
        return JsonResponse({
            'labels': [d['marketing_channel'] or 'Unknown' for d in data],
            'data': [float(d['value']) for d in data],
        })
    
    return JsonResponse({'error': 'Invalid chart type'}, status=400)

