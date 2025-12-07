import json
import csv
import os
from datetime import datetime
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, FileResponse
from django.conf import settings
from django.db.models import Sum, Count, Avg
from django.core.paginator import Paginator
from io import BytesIO, StringIO

# Try to import WeasyPrint, but make it optional
try:
    from weasyprint import HTML
    WEASYPRINT_AVAILABLE = True
except (ImportError, OSError) as e:
    WEASYPRINT_AVAILABLE = False
    HTML = None

from .models import Report
from upload.models import Record, Dataset
from users.decorators import manager_required


@login_required
@manager_required
def report_list(request):
    """List all generated reports"""
    reports = Report.objects.filter(generated_by=request.user).order_by('-generated_at')
    
    # Admin can see all reports
    if request.user.is_administrator():
        reports = Report.objects.all().order_by('-generated_at')
    
    paginator = Paginator(reports, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'reports/report_list.html', {'page_obj': page_obj})


@login_required
@manager_required
def generate_report(request):
    """Generate a new report"""
    if request.method == 'POST':
        report_type = request.POST.get('report_type', 'pdf')
        date_from = request.POST.get('date_from')
        date_to = request.POST.get('date_to')
        category = request.POST.get('category', '')
        region = request.POST.get('region', '')
        channel = request.POST.get('channel', '')
        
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
        avg_order_value = total_revenue / Decimal(str(total_orders)) if total_orders > 0 else Decimal('0')
        conversion_rate = (Decimal(str(total_orders)) / Decimal(str(total_visitors))) * Decimal('100') if total_visitors > 0 else Decimal('0')
        total_cost = records.aggregate(Sum('cost'))['cost__sum']
        profit = total_revenue - total_cost if total_cost is not None else None
        
        # Get chart data
        revenue_data = records.values('date').annotate(value=Sum('revenue')).order_by('date')
        category_data = records.values('category').annotate(value=Sum('revenue')).order_by('-value')[:10]
        region_data = records.values('region').annotate(value=Sum('revenue')).order_by('-value')[:10]
        channel_data = records.values('marketing_channel').annotate(value=Sum('revenue')).order_by('-value')
        
        # Store parameters
        parameters = {
            'date_from': date_from,
            'date_to': date_to,
            'category': category,
            'region': region,
            'channel': channel,
        }
        
        # Generate report
        report_name = f"Business_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        if report_type == 'pdf':
            if not WEASYPRINT_AVAILABLE:
                messages.error(
                    request, 
                    'PDF generation is not available. WeasyPrint requires additional system libraries. '
                    'Please use CSV export or install WeasyPrint dependencies. '
                    'See README.md for installation instructions.'
                )
                return redirect('generate_report')
            
            response, file_path = generate_pdf_report(
                report_name, total_revenue, total_orders, total_visitors,
                avg_order_value, conversion_rate, profit,
                revenue_data, category_data, region_data, channel_data,
                parameters, save_to_disk=True
            )
            
            # Save report metadata
            report = Report.objects.create(
                name=report_name,
                report_type='pdf',
                file_path=file_path,
                generated_by=request.user,
                parameters=json.dumps(parameters)
            )
            
            messages.success(request, 'PDF report generated successfully.')
            return response
        
        elif report_type == 'csv':
            response, file_path = generate_csv_report(records, report_name, parameters, save_to_disk=True)
            
            # Save report metadata
            report = Report.objects.create(
                name=report_name,
                report_type='csv',
                file_path=file_path,
                generated_by=request.user,
                parameters=json.dumps(parameters)
            )
            
            messages.success(request, 'CSV report generated successfully.')
            return response
        
        else:
            messages.error(request, 'Invalid report type.')
            return redirect('generate_report')
    
    # Get filter options
    records = Record.objects.all()
    if not request.user.is_administrator():
        user_datasets = Dataset.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
        records = records.filter(dataset_id__in=user_datasets)
    
    categories = records.values_list('category', flat=True).distinct().exclude(category='')
    regions = records.values_list('region', flat=True).distinct().exclude(region='')
    channels = records.values_list('marketing_channel', flat=True).distinct().exclude(marketing_channel='')
    
    return render(request, 'reports/generate_report.html', {
        'categories': categories,
        'regions': regions,
        'channels': channels,
    })


def generate_pdf_report(name, revenue, orders, visitors, aov, conversion, profit,
                       revenue_data, category_data, region_data, channel_data, parameters, save_to_disk=False):
    """Generate PDF report using WeasyPrint"""
    profit_html = ''
    if profit is not None:
        profit_html = f'<div class="kpi-card"><div class="kpi-label">Profit</div><div class="kpi-value">${float(profit):,.2f}</div></div>'
    
    category_rows = ''.join([f'<tr><td>{d.get("category") or "Uncategorized"}</td><td>${float(d.get("value", 0)):,.2f}</td></tr>' for d in category_data])
    region_rows = ''.join([f'<tr><td>{d.get("region") or "Unknown"}</td><td>${float(d.get("value", 0)):,.2f}</td></tr>' for d in region_data])
    channel_rows = ''.join([f'<tr><td>{d.get("marketing_channel") or "Unknown"}</td><td>${float(d.get("value", 0)):,.2f}</td></tr>' for d in channel_data])
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>{name}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; }}
            h1 {{ color: #333; }}
            .kpi-section {{ margin: 20px 0; }}
            .kpi-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; }}
            .kpi-card {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
            .kpi-label {{ font-size: 12px; color: #666; }}
            .kpi-value {{ font-size: 24px; font-weight: bold; color: #333; }}
            table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #4CAF50; color: white; }}
            .section {{ margin: 30px 0; }}
        </style>
    </head>
    <body>
        <h1>Business Analytics Report</h1>
        <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><strong>Date Range:</strong> {parameters.get('date_from', 'All')} to {parameters.get('date_to', 'All')}</p>
        
        <div class="kpi-section">
            <h2>Key Performance Indicators</h2>
            <div class="kpi-grid">
                <div class="kpi-card">
                    <div class="kpi-label">Total Revenue</div>
                    <div class="kpi-value">${float(revenue):,.2f}</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Total Orders</div>
                    <div class="kpi-value">{orders:,}</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Total Visitors</div>
                    <div class="kpi-value">{visitors:,}</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Average Order Value</div>
                    <div class="kpi-value">${float(aov):,.2f}</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-label">Conversion Rate</div>
                    <div class="kpi-value">{float(conversion):.2f}%</div>
                </div>
                {profit_html}
            </div>
        </div>
        
        <div class="section">
            <h2>Revenue by Category (Top 10)</h2>
            <table>
                <tr><th>Category</th><th>Revenue</th></tr>
                {category_rows}
            </table>
        </div>
        
        <div class="section">
            <h2>Revenue by Region (Top 10)</h2>
            <table>
                <tr><th>Region</th><th>Revenue</th></tr>
                {region_rows}
            </table>
        </div>
        
        <div class="section">
            <h2>Revenue by Marketing Channel</h2>
            <table>
                <tr><th>Channel</th><th>Revenue</th></tr>
                {channel_rows}
            </table>
        </div>
    </body>
    </html>
    """
    
    html = HTML(string=html_content)
    pdf_file = html.write_pdf()
    
    file_path = None
    if save_to_disk:
        # Ensure media/reports directory exists
        reports_dir = os.path.join(str(settings.MEDIA_ROOT), 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        
        # Save file to disk
        file_path = os.path.join(reports_dir, f"{name}.pdf")
        with open(file_path, 'wb') as f:
            f.write(pdf_file)
        file_path = os.path.join('reports', f"{name}.pdf")  # Relative path for storage
    
    response = HttpResponse(pdf_file, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{name}.pdf"'
    return response, file_path


def generate_csv_report(records, name, parameters, save_to_disk=False):
    """Generate CSV report"""
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Revenue', 'Orders', 'Visitors', 'Category', 'Region', 'Marketing Channel', 'Cost'])
    
    for record in records.order_by('date'):
        writer.writerow([
            record.date,
            record.revenue,
            record.orders,
            record.visitors,
            record.category,
            record.region,
            record.marketing_channel,
            record.cost or '',
        ])
    
    csv_content = output.getvalue()
    output.close()
    
    file_path = None
    if save_to_disk:
        # Ensure media/reports directory exists
        reports_dir = os.path.join(str(settings.MEDIA_ROOT), 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        
        # Save file to disk
        file_path = os.path.join(reports_dir, f"{name}.csv")
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(csv_content)
        file_path = os.path.join('reports', f"{name}.csv")  # Relative path for storage
    
    response = HttpResponse(csv_content, content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{name}.csv"'
    return response, file_path


@login_required
def download_report(request, report_id):
    """Download a previously generated report"""
    report = get_object_or_404(Report, id=report_id)
    
    # Check permissions
    if not request.user.is_administrator() and report.generated_by != request.user:
        messages.error(request, 'You do not have permission to download this report.')
        return redirect('report_list')
    
    # Construct full file path
    if report.file_path:
        full_path = os.path.join(str(settings.MEDIA_ROOT), report.file_path)
        if os.path.exists(full_path):
            file_extension = 'pdf' if report.report_type == 'pdf' else 'csv'
            return FileResponse(open(full_path, 'rb'), as_attachment=True, filename=f"{report.name}.{file_extension}")
    
    # If file doesn't exist, try to regenerate it from stored parameters
    try:
        parameters = json.loads(report.parameters) if report.parameters else {}
        
        # Build query
        records = Record.objects.all()
        
        # Filter by user role
        if not request.user.is_administrator():
            user_datasets = Dataset.objects.filter(uploaded_by=request.user).values_list('id', flat=True)
            records = records.filter(dataset_id__in=user_datasets)
        
        # Apply filters from parameters
        if parameters.get('date_from'):
            try:
                date_from_obj = datetime.strptime(parameters['date_from'], '%Y-%m-%d').date()
                records = records.filter(date__gte=date_from_obj)
            except:
                pass
        
        if parameters.get('date_to'):
            try:
                date_to_obj = datetime.strptime(parameters['date_to'], '%Y-%m-%d').date()
                records = records.filter(date__lte=date_to_obj)
            except:
                pass
        
        if parameters.get('category'):
            records = records.filter(category=parameters['category'])
        if parameters.get('region'):
            records = records.filter(region=parameters['region'])
        if parameters.get('channel'):
            records = records.filter(marketing_channel=parameters['channel'])
        
        # Calculate KPIs
        total_revenue = records.aggregate(Sum('revenue'))['revenue__sum'] or Decimal('0')
        total_orders = records.aggregate(Sum('orders'))['orders__sum'] or 0
        total_visitors = records.aggregate(Sum('visitors'))['visitors__sum'] or 0
        avg_order_value = total_revenue / Decimal(str(total_orders)) if total_orders > 0 else Decimal('0')
        conversion_rate = (Decimal(str(total_orders)) / Decimal(str(total_visitors))) * Decimal('100') if total_visitors > 0 else Decimal('0')
        total_cost = records.aggregate(Sum('cost'))['cost__sum']
        profit = total_revenue - total_cost if total_cost is not None else None
        
        # Get chart data
        revenue_data = records.values('date').annotate(value=Sum('revenue')).order_by('date')
        category_data = records.values('category').annotate(value=Sum('revenue')).order_by('-value')[:10]
        region_data = records.values('region').annotate(value=Sum('revenue')).order_by('-value')[:10]
        channel_data = records.values('marketing_channel').annotate(value=Sum('revenue')).order_by('-value')
        
        # Regenerate report
        if report.report_type == 'pdf':
            if not WEASYPRINT_AVAILABLE:
                messages.error(request, 'PDF generation is not available. Cannot regenerate report.')
                return redirect('report_list')
            response, file_path = generate_pdf_report(
                report.name, total_revenue, total_orders, total_visitors,
                avg_order_value, conversion_rate, profit,
                revenue_data, category_data, region_data, channel_data,
                parameters, save_to_disk=True
            )
            # Update file_path in database
            report.file_path = file_path
            report.save()
            return response
        elif report.report_type == 'csv':
            response, file_path = generate_csv_report(records, report.name, parameters, save_to_disk=True)
            # Update file_path in database
            report.file_path = file_path
            report.save()
            return response
    except Exception as e:
        messages.error(request, f'Could not regenerate report: {str(e)}')
        return redirect('report_list')
    
    messages.error(request, 'Report file not found and could not be regenerated.')
    return redirect('report_list')


@login_required
@manager_required
def delete_report(request, report_id):
    """Delete a report"""
    report = get_object_or_404(Report, id=report_id)
    
    # Check permissions
    if not request.user.is_administrator() and report.generated_by != request.user:
        messages.error(request, 'You do not have permission to delete this report.')
        return redirect('report_list')
    
    if request.method == 'POST':
        if report.file_path:
            full_path = os.path.join(str(settings.MEDIA_ROOT), report.file_path)
            if os.path.exists(full_path):
                os.remove(full_path)
        report.delete()
        messages.success(request, 'Report deleted successfully.')
        return redirect('report_list')
    
    return render(request, 'reports/report_confirm_delete.html', {'report': report})

