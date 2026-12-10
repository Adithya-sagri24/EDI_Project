from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('role-error/', views.role_error, name='role_error'),
    path('access-denied/', views.access_denied, name='access_denied'),
    path('login/', views.RoleBasedLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('dashboard/', views.admin_dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('audits/', views.audit_list, name='audit_list'),
    path('audits/create/', views.audit_create, name='audit_create'),
    path('audits/<str:audit_id>/edit/', views.audit_edit, name='audit_edit'),
    path('audits/<str:audit_id>/', views.audit_detail, name='audit_detail'),
    path('audits/<str:audit_id>/update-status/', views.update_audit_status, name='update_audit_status'),
    path('findings/create/', views.finding_create, name='finding_create'),
    path('action-items/', views.action_item_list, name='action_item_list'),
    path('action-items/create/', views.action_item_form, name='action_item_create'),
    path('action-items/<str:item_id>/edit/', views.action_item_form, name='action_item_edit'),
    path('action-items/<str:item_id>/update-status/', views.update_action_item_status, name='update_action_item_status'),
    path('compliance/', views.compliance_list, name='compliance_list'),
    path('compliance/export/', views.compliance_export, name='compliance_export'),
    path('compliance/create/', views.compliance_form, name='compliance_create'),
    path('compliance/<str:rule_id>/edit/', views.compliance_form, name='compliance_edit'),
    path('reports/', views.reports, name='reports'),
    path('reports/pdf/', views.export_report_pdf, name='export_report_pdf'),
]



