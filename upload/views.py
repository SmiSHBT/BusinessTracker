import os
import json
import pandas as pd
from datetime import datetime
from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.conf import settings
from django.core.paginator import Paginator
from django.db import transaction
from .models import Dataset, Record, UploadLog
from .forms import DatasetUploadForm
from users.decorators import can_upload_required, admin_required


@login_required
@can_upload_required
def upload_dataset(request):
    """Upload and process dataset"""
    if request.method == 'POST':
        form = DatasetUploadForm(request.POST, request.FILES)
        if form.is_valid():
            file = request.FILES['file']
            
            # Validate file size
            if file.size > settings.MAX_UPLOAD_SIZE:
                messages.error(request, f'File size exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE / 1024 / 1024}MB')
                return render(request, 'upload/upload.html', {'form': form})
            
            # Save file
            upload_dir = settings.MEDIA_ROOT / 'uploads'
            upload_dir.mkdir(parents=True, exist_ok=True)
            
            file_path = upload_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.name}"
            with open(file_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)
            
            # Create dataset record
            dataset = Dataset.objects.create(
                name=form.cleaned_data.get('name', file.name),
                file_name=file.name,
                file_path=str(file_path),
                file_size=file.size,
                file_type=file.name.split('.')[-1].lower(),
                uploaded_by=request.user,
                status='processing'
            )
            
            # Process file asynchronously (in production, use Celery)
            try:
                process_dataset(dataset)
                messages.success(request, f'Dataset "{dataset.name}" uploaded and processed successfully.')
                return redirect('dataset_detail', dataset_id=dataset.id)
            except Exception as e:
                dataset.status = 'failed'
                dataset.save()
                UploadLog.objects.create(
                    dataset=dataset,
                    log_type='error',
                    message=f'Processing failed: {str(e)}'
                )
                messages.error(request, f'Error processing dataset: {str(e)}')
                return redirect('upload')
    else:
        form = DatasetUploadForm()
    
    # Get upload history
    datasets = Dataset.objects.filter(uploaded_by=request.user).order_by('-uploaded_at')[:10]
    return render(request, 'upload/upload.html', {
        'form': form,
        'datasets': datasets
    })


def process_dataset(dataset):
    """Process uploaded dataset file"""
    try:
        # Read file based on type
        file_path = dataset.file_path
        file_ext = dataset.file_type.lower()
        
        if file_ext == 'csv':
            df = pd.read_csv(file_path)
        elif file_ext in ['xlsx', 'xls']:
            df = pd.read_excel(file_path)
        else:
            raise ValueError(f'Unsupported file type: {file_ext}')
        
        # Detect columns
        column_mapping = detect_columns(df.columns.tolist())
        dataset.column_mapping = json.dumps(column_mapping)
        dataset.save()
        
        # Process rows
        total_rows = len(df)
        valid_count = 0
        invalid_count = 0
        
        required_fields = ['date', 'revenue', 'orders', 'visitors']
        missing_fields = [f for f in required_fields if column_mapping.get(f) is None]
        
        if missing_fields:
            UploadLog.objects.create(
                dataset=dataset,
                log_type='error',
                message=f'Missing required columns: {", ".join(missing_fields)}'
            )
            dataset.status = 'failed'
            dataset.save()
            return
        
        # Process each row
        records_to_create = []
        for idx, row in df.iterrows():
            try:
                record_data = extract_record_data(row, column_mapping, idx + 2)  # +2 for header and 0-index
                if record_data:
                    records_to_create.append(Record(dataset=dataset, **record_data))
                    valid_count += 1
                else:
                    invalid_count += 1
            except Exception as e:
                UploadLog.objects.create(
                    dataset=dataset,
                    log_type='error',
                    message=f'Row {idx + 2}: {str(e)}',
                    row_number=idx + 2
                )
                invalid_count += 1
        
        # Bulk create records
        if records_to_create:
            Record.objects.bulk_create(records_to_create, batch_size=1000)
        
        # Update dataset
        dataset.total_rows = total_rows
        dataset.valid_rows = valid_count
        dataset.invalid_rows = invalid_count
        dataset.status = 'completed'
        dataset.save()
        
        UploadLog.objects.create(
            dataset=dataset,
            log_type='info',
            message=f'Processing completed: {valid_count} valid, {invalid_count} invalid rows'
        )
        
    except Exception as e:
        dataset.status = 'failed'
        dataset.save()
        UploadLog.objects.create(
            dataset=dataset,
            log_type='error',
            message=f'Processing error: {str(e)}'
        )
        raise


def detect_columns(columns):
    """Auto-detect column mappings"""
    mapping = {}
    column_lower = [c.lower().strip() for c in columns]
    
    # Date field
    date_keywords = ['date', 'time', 'day', 'timestamp']
    for keyword in date_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['date'] = columns[i]
                break
        if 'date' in mapping:
            break
    
    # Revenue field
    revenue_keywords = ['revenue', 'sales', 'income', 'amount', 'total']
    for keyword in revenue_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['revenue'] = columns[i]
                break
        if 'revenue' in mapping:
            break
    
    # Orders field
    order_keywords = ['order', 'orders', 'transaction', 'transactions']
    for keyword in order_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['orders'] = columns[i]
                break
        if 'orders' in mapping:
            break
    
    # Visitors field
    visitor_keywords = ['visitor', 'visitors', 'user', 'users', 'traffic']
    for keyword in visitor_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['visitors'] = columns[i]
                break
        if 'visitors' in mapping:
            break
    
    # Category field
    category_keywords = ['category', 'cat', 'product_category', 'type']
    for keyword in category_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['category'] = columns[i]
                break
        if 'category' in mapping:
            break
    
    # Region field
    region_keywords = ['region', 'location', 'country', 'state', 'area']
    for keyword in region_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['region'] = columns[i]
                break
        if 'region' in mapping:
            break
    
    # Marketing channel field
    channel_keywords = ['channel', 'marketing', 'source', 'campaign', 'medium']
    for keyword in channel_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['marketing_channel'] = columns[i]
                break
        if 'marketing_channel' in mapping:
            break
    
    # Cost field
    cost_keywords = ['cost', 'expense', 'spend', 'investment']
    for keyword in cost_keywords:
        for i, col in enumerate(column_lower):
            if keyword in col:
                mapping['cost'] = columns[i]
                break
        if 'cost' in mapping:
            break
    
    return mapping


def extract_record_data(row, column_mapping, row_num):
    """Extract and validate record data from a row"""
    try:
        # Date
        date_str = str(row[column_mapping['date']]).strip()
        try:
            date = pd.to_datetime(date_str).date()
        except:
            # Try common formats
            for fmt in ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d']:
                try:
                    date = datetime.strptime(date_str, fmt).date()
                    break
                except:
                    continue
            else:
                raise ValueError(f'Invalid date format: {date_str}')
        
        # Revenue
        revenue_str = str(row[column_mapping['revenue']]).strip()
        try:
            revenue = Decimal(str(revenue_str).replace(',', '').replace('$', ''))
            if revenue < 0:
                raise ValueError('Revenue cannot be negative')
        except (ValueError, InvalidOperation):
            raise ValueError(f'Invalid revenue value: {revenue_str}')
        
        # Orders
        orders_str = str(row[column_mapping['orders']]).strip()
        try:
            orders = int(float(orders_str))
            if orders < 0:
                raise ValueError('Orders cannot be negative')
        except (ValueError, TypeError):
            raise ValueError(f'Invalid orders value: {orders_str}')
        
        # Visitors
        visitors_str = str(row[column_mapping['visitors']]).strip()
        try:
            visitors = int(float(visitors_str))
            if visitors < 0:
                raise ValueError('Visitors cannot be negative')
        except (ValueError, TypeError):
            raise ValueError(f'Invalid visitors value: {visitors_str}')
        
        # Optional fields
        category = str(row.get(column_mapping.get('category', ''), '')).strip() if column_mapping.get('category') else ''
        region = str(row.get(column_mapping.get('region', ''), '')).strip() if column_mapping.get('region') else ''
        marketing_channel = str(row.get(column_mapping.get('marketing_channel', ''), '')).strip() if column_mapping.get('marketing_channel') else ''
        
        cost = None
        if column_mapping.get('cost'):
            cost_str = str(row.get(column_mapping['cost'], '')).strip()
            if cost_str and cost_str.lower() not in ['', 'nan', 'none', 'null']:
                try:
                    cost = Decimal(str(cost_str).replace(',', '').replace('$', ''))
                    if cost < 0:
                        cost = None  # Ignore negative costs
                except (ValueError, InvalidOperation):
                    cost = None
        
        return {
            'date': date,
            'revenue': revenue,
            'orders': orders,
            'visitors': visitors,
            'category': category[:100] if category else '',
            'region': region[:100] if region else '',
            'marketing_channel': marketing_channel[:100] if marketing_channel else '',
            'cost': cost,
        }
    except Exception as e:
        raise ValueError(str(e))


@login_required
def dataset_list(request):
    """List all datasets"""
    datasets = Dataset.objects.all()
    
    # Filter by user role
    if not request.user.is_administrator():
        datasets = datasets.filter(uploaded_by=request.user)
    
    # Search
    search = request.GET.get('search', '')
    if search:
        datasets = datasets.filter(name__icontains=search)
    
    paginator = Paginator(datasets, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'upload/dataset_list.html', {
        'page_obj': page_obj,
        'search': search
    })


@login_required
def dataset_detail(request, dataset_id):
    """View dataset details"""
    dataset = get_object_or_404(Dataset, id=dataset_id)
    
    # Check permissions
    if not request.user.is_administrator() and dataset.uploaded_by != request.user:
        messages.error(request, 'You do not have permission to view this dataset.')
        return redirect('dataset_list')
    
    # Get logs
    logs = UploadLog.objects.filter(dataset=dataset).order_by('-created_at')[:50]
    
    # Parse column mapping
    column_mapping = {}
    if dataset.column_mapping:
        try:
            column_mapping = json.loads(dataset.column_mapping)
        except:
            pass
    
    return render(request, 'upload/dataset_detail.html', {
        'dataset': dataset,
        'logs': logs,
        'column_mapping': column_mapping
    })


@login_required
@admin_required
def dataset_delete(request, dataset_id):
    """Delete a dataset"""
    dataset = get_object_or_404(Dataset, id=dataset_id)
    
    if request.method == 'POST':
        # Delete file
        if os.path.exists(dataset.file_path):
            os.remove(dataset.file_path)
        
        # Delete dataset (cascade will delete records and logs)
        dataset.delete()
        messages.success(request, f'Dataset "{dataset.name}" deleted successfully.')
        return redirect('dataset_list')
    
    return render(request, 'upload/dataset_confirm_delete.html', {'dataset': dataset})


@login_required
def dataset_records(request, dataset_id):
    """View records for a dataset (paginated)"""
    dataset = get_object_or_404(Dataset, id=dataset_id)
    
    # Check permissions
    if not request.user.is_administrator() and dataset.uploaded_by != request.user:
        messages.error(request, 'You do not have permission to view this dataset.')
        return redirect('dataset_list')
    
    records = Record.objects.filter(dataset=dataset).order_by('-date')
    
    # Filters
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    category = request.GET.get('category')
    region = request.GET.get('region')
    channel = request.GET.get('channel')
    
    if date_from:
        records = records.filter(date__gte=date_from)
    if date_to:
        records = records.filter(date__lte=date_to)
    if category:
        records = records.filter(category=category)
    if region:
        records = records.filter(region=region)
    if channel:
        records = records.filter(marketing_channel=channel)
    
    paginator = Paginator(records, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Get unique values for filters
    categories = Record.objects.filter(dataset=dataset).values_list('category', flat=True).distinct().exclude(category='')
    regions = Record.objects.filter(dataset=dataset).values_list('region', flat=True).distinct().exclude(region='')
    channels = Record.objects.filter(dataset=dataset).values_list('marketing_channel', flat=True).distinct().exclude(marketing_channel='')
    
    return render(request, 'upload/dataset_records.html', {
        'dataset': dataset,
        'page_obj': page_obj,
        'categories': categories,
        'regions': regions,
        'channels': channels,
        'filters': {
            'date_from': date_from,
            'date_to': date_to,
            'category': category,
            'region': region,
            'channel': channel,
        }
    })


@login_required
@can_upload_required
def api_upload_dataset(request):
    """API endpoint for AJAX upload"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    # Similar to upload_dataset but return JSON
    return JsonResponse({'error': 'Not implemented'}, status=501)

