from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from studio_api import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.index, name='index'),
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('calendar/', views.calendar_view, name='calendar'),
    path('earnings/', views.earnings_view, name='earnings'),
    path('cars/', views.car_db_view, name='car_db'),
    path('cars/action/', views.car_action, name='car_action'),
    path('cars/<int:pk>/action/', views.car_action, name='car_edit_delete'),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('masters/manage/', views.master_manage, name='master_manage'),
    path('masters/<int:pk>/manage/', views.master_manage, name='master_edit'),
    path('masters/<int:master_id>/payout/', views.payout_master, name='payout_master'),
    path('job/create/', views.job_create, name='job_create'),
    path('job/<int:pk>/edit/', views.job_edit, name='job_edit'),
    path('job/<int:pk>/status/', views.job_status_update, name='job_status_update'),
]
