from django.contrib import admin
from .models import UserProfile, Car, Service, Job

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'role', 'commission_rate')
    list_filter = ('role',)

@admin.register(Car)
class CarAdmin(admin.ModelAdmin):
    list_display = ('plate_number', 'model', 'owner_name')
    search_fields = ('plate_number', 'model')

@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'base_price')

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ('car', 'service', 'master', 'status', 'scheduled_date')
    list_filter = ('status', 'master')
    search_fields = ('car__plate_number',)
