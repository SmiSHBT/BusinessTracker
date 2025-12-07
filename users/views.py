from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from .models import CustomUser, SystemSettings
from .decorators import admin_required
from .forms import UserForm, SystemSettingsForm


@login_required
@admin_required
def user_list(request):
    """List all users"""
    users = CustomUser.objects.all().order_by('-created_at')
    return render(request, 'users/user_list.html', {'users': users})


@login_required
@admin_required
def user_add(request):
    """Add a new user"""
    if request.method == 'POST':
        form = UserForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'User {user.email} created successfully.')
            return redirect('user_list')
    else:
        form = UserForm()
    return render(request, 'users/user_form.html', {'form': form, 'action': 'Add'})


@login_required
@admin_required
def user_edit(request, user_id):
    """Edit an existing user"""
    user = get_object_or_404(CustomUser, id=user_id)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user)
        if form.is_valid():
            user = form.save()
            messages.success(request, f'User {user.email} updated successfully.')
            return redirect('user_list')
    else:
        form = UserForm(instance=user)
    return render(request, 'users/user_form.html', {'form': form, 'user': user, 'action': 'Edit'})


@login_required
@admin_required
def user_delete(request, user_id):
    """Delete a user"""
    user = get_object_or_404(CustomUser, id=user_id)
    if request.user.id == user.id:
        messages.error(request, 'You cannot delete your own account.')
        return redirect('user_list')
    
    if request.method == 'POST':
        email = user.email
        user.delete()
        messages.success(request, f'User {email} deleted successfully.')
        return redirect('user_list')
    
    return render(request, 'users/user_confirm_delete.html', {'user': user})


@login_required
@admin_required
def settings_page(request):
    """System settings page"""
    if request.method == 'POST':
        form = SystemSettingsForm(request.POST)
        if form.is_valid():
            key = form.cleaned_data['key']
            value = form.cleaned_data['value']
            setting, created = SystemSettings.objects.update_or_create(
                key=key,
                defaults={'value': value, 'updated_by': request.user}
            )
            messages.success(request, f'Setting {key} updated successfully.')
            return redirect('settings')
    else:
        form = SystemSettingsForm()
    
    settings_list = SystemSettings.objects.all()
    return render(request, 'users/settings.html', {
        'form': form,
        'settings_list': settings_list
    })

