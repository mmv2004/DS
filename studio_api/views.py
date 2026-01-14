from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from .models import Job, Car, Service, UserProfile
from django.db.models import Sum, Count, Q
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from datetime import datetime, timedelta
import json

@login_required
def index(request):
    try:
        if request.user.profile.role == 'admin':
            return redirect('admin_dashboard')
    except UserProfile.DoesNotExist:
        if request.user.is_staff:
            return redirect('admin_dashboard')
    return redirect('calendar')

@login_required
def calendar_view(request):
    show_all = request.GET.get('all', '0') == '1'
    is_admin = False
    try:
        is_admin = request.user.profile.role == 'admin'
    except UserProfile.DoesNotExist:
        is_admin = request.user.is_staff

    if is_admin or show_all:
        jobs = Job.objects.all()
    else:
        jobs = Job.objects.filter(master=request.user)
    
    jobs = jobs.select_related('car', 'service', 'master', 'master__profile').order_by('scheduled_date')
    return render(request, 'calendar.html', {'jobs': jobs, 'show_all': show_all, 'is_admin': is_admin})

@login_required
def earnings_view(request):
    is_admin = False
    try:
        is_admin = request.user.profile.role == 'admin'
    except UserProfile.DoesNotExist:
        is_admin = request.user.is_staff

    if is_admin:
        masters = User.objects.filter(profile__role='master').select_related('profile')
        period = request.GET.get('period', 'month')
        now = timezone.now()
        if period == 'day':
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif period == 'week':
            start_date = now - timedelta(days=now.weekday())
        else:
            start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
        master_stats = []
        for m in masters:
            m_jobs = Job.objects.filter(master=m, status='completed', is_paid=False, scheduled_date__gte=start_date)
            rev = m_jobs.aggregate(Sum('actual_price'))['actual_price__sum'] or 0
            earn = float(rev) * (m.profile.commission_rate / 100)
            master_stats.append({
                'master': m,
                'revenue': rev,
                'earnings': earn,
                'count': m_jobs.count()
            })
        return render(request, 'admin_earnings.html', {'master_stats': master_stats, 'period': period})

    # Master view
    period = request.GET.get('period', 'month')
    now = timezone.now()
    if period == 'day':
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == 'week':
        start_date = now - timedelta(days=now.weekday())
    else:
        start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    jobs = Job.objects.filter(master=request.user, status='completed', scheduled_date__gte=start_date).select_related('car', 'service')
    total_revenue = jobs.filter(is_paid=False).aggregate(Sum('actual_price'))['actual_price__sum'] or 0
    
    rate = 30
    try:
        rate = request.user.profile.commission_rate
    except UserProfile.DoesNotExist:
        pass

    earnings = float(total_revenue) * (rate / 100)
    
    chart_data = []
    for j in jobs.order_by('completion_date'):
        chart_data.append({
            'label': j.completion_date.strftime('%d.%m'),
            'value': j.actual_price,
            'earned': float(j.actual_price) * (rate/100)
        })

    return render(request, 'earnings.html', {
        'jobs': jobs.order_by('-completion_date'),
        'total_revenue': total_revenue,
        'earnings': earnings,
        'period': period,
        'chart_data': chart_data
    })

@staff_member_required
def payout_master(request, master_id):
    if request.method == 'POST':
        Job.objects.filter(master_id=master_id, status='completed', is_paid=False).update(is_paid=True)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)

@login_required
def car_db_view(request):
    query = request.GET.get('q', '')
    if query:
        cars = Car.objects.filter(Q(plate_number__icontains=query) | Q(model__icontains=query))
    else:
        cars = Car.objects.all().order_by('-created_at')[:20]
    
    cars = cars.prefetch_related('jobs', 'jobs__service', 'jobs__master__profile')
    return render(request, 'car_db.html', {'cars': cars, 'query': query})

@staff_member_required
def car_action(request, pk=None):
    if request.method == 'POST':
        action = request.POST.get('action')
        plate = request.POST.get('plate_number')
        model = request.POST.get('model')
        owner = request.POST.get('owner_name')
        phone = request.POST.get('owner_phone')

        if action == 'delete' and pk:
            get_object_or_404(Car, pk=pk).delete()
        else:
            if not pk and Car.objects.filter(plate_number=plate).exists():
                messages.error(request, f"Автомобиль с номером {plate} уже есть в базе!")
                return redirect('car_db')
                
            if pk:
                car = get_object_or_404(Car, pk=pk)
                if car.plate_number != plate and Car.objects.filter(plate_number=plate).exists():
                    messages.error(request, f"Автомобиль с номером {plate} уже есть в базе!")
                    return redirect('car_db')
                car.plate_number, car.model, car.owner_name, car.owner_phone = plate, model, owner, phone
                car.save()
            else:
                Car.objects.create(plate_number=plate, model=model, owner_name=owner, owner_phone=phone)
    return redirect('car_db')

@staff_member_required
def admin_dashboard(request):
    jobs = Job.objects.all().select_related('car', 'service', 'master', 'master__profile').order_by('-scheduled_date')
    masters = User.objects.filter(profile__role='master').select_related('profile')
    services = Service.objects.all()
    cars = Car.objects.all()
    return render(request, 'admin_dashboard.html', {
        'jobs': jobs, 'masters': masters, 'services': services, 'cars': cars,
        'jobs_in_progress': jobs.filter(status='in_progress')
    })

@staff_member_required
def master_manage(request, pk=None):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        commission_rate = request.POST.get('commission_rate')
        
        if pk:
            user = get_object_or_404(User, pk=pk)
            profile = user.profile
            profile.full_name = full_name
            profile.commission_rate = commission_rate
            profile.save()
            
            new_password = request.POST.get('password')
            if new_password:
                user.set_password(new_password)
                user.save()
            
            new_username = request.POST.get('username')
            if new_username:
                user.username = new_username
                user.save()
        else:
            username = request.POST.get('username')
            password = request.POST.get('password')
            user = User.objects.create_user(username=username, password=password)
            UserProfile.objects.create(
                user=user, role='master',
                full_name=full_name,
                commission_rate=commission_rate
            )
            
    return redirect('admin_dashboard')

@staff_member_required
def job_create(request):
    if request.method == 'POST':
        try:
            car_id = request.POST.get('car')
            service_id = request.POST.get('service')
            master_id = request.POST.get('master')
            price = int(request.POST.get('actual_price', 0))
            dt_str = request.POST.get('scheduled_date')
            
            errors = []
            if not car_id: errors.append("Выберите автомобиль")
            if not service_id: errors.append("Выберите услугу")
            if not master_id: errors.append("Выберите мастера")
            if not dt_str: errors.append("Выберите дату")
            
            if not errors:
                dt = timezone.make_aware(datetime.strptime(dt_str, '%Y-%m-%dT%H:%M'))
                if price < 0: errors.append("Цена не может быть отрицательной")
                if dt < timezone.now(): errors.append("Нельзя создать запись в прошлом")
                if not (8 <= dt.hour < 21): errors.append("Салон работает с 08:00 до 21:00")
            
            if errors:
                return JsonResponse({'status': 'error', 'message': " | ".join(errors)}, status=400)

            Job.objects.create(
                car_id=car_id, 
                service_id=service_id,
                master_id=master_id, 
                scheduled_date=dt,
                actual_price=price, 
                comments=request.POST.get('comments')
            )
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
            
    return redirect('admin_dashboard')

@staff_member_required
def job_edit(request, pk):
    job = get_object_or_404(Job, pk=pk)
    if request.method == 'POST':
        if job.status in ['in_progress', 'completed']:
             return JsonResponse({'status': 'error', 'message': f"Задание в статусе '{job.get_status_display()}' нельзя редактировать"}, status=400)
             
        try:
            price = int(request.POST.get('actual_price', 0))
            if price < 0:
                return JsonResponse({'status': 'error', 'message': "Цена не может быть отрицательной"}, status=400)
            
            job.car_id = request.POST.get('car')
            job.service_id = request.POST.get('service')
            job.master_id = request.POST.get('master')
            dt_str = request.POST.get('scheduled_date')
            job.scheduled_date = timezone.make_aware(datetime.strptime(dt_str, '%Y-%m-%dT%H:%M'))
            job.actual_price = price
            job.status = request.POST.get('status')
            job.comments = request.POST.get('comments')
            job.save()
            return JsonResponse({'status': 'ok'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
            
    return redirect('admin_dashboard')

@login_required
def job_status_update(request, pk):
    job = get_object_or_404(Job, pk=pk)
    if request.method == 'POST' and (request.user.is_staff or job.master == request.user):
        status = request.POST.get('status')
        if status in dict(Job.STATUS_CHOICES):
            job.status = status
            if status == 'completed': 
                job.completion_date = timezone.now()
            job.save()
            return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'}, status=400)
