from django.contrib import admin
from .models import UserProfile, Audit, Finding, ActionItem, ComplianceRule


class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'department')
    list_filter = ('role',)
    search_fields = ('user__username', 'department')


class AuditAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'type', 'department', 'date', 'status')
    list_filter = ('type', 'status', 'department')
    search_fields = ('id', 'title', 'department')


class FindingAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'audit', 'severity', 'status', 'date')
    list_filter = ('severity', 'status')
    search_fields = ('id', 'title', 'audit__id')


class ActionItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'assigned_to_name', 'deadline', 'status')
    list_filter = ('status',)
    search_fields = ('id', 'title', 'assigned_to_name')


class ComplianceRuleAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'status', 'last_checked', 'owner')
    list_filter = ('status', 'category')
    search_fields = ('id', 'name', 'category', 'owner')


try:
    admin.site.register(UserProfile, UserProfileAdmin)
    admin.site.register(Audit, AuditAdmin)
    admin.site.register(Finding, FindingAdmin)
    admin.site.register(ActionItem, ActionItemAdmin)
    admin.site.register(ComplianceRule, ComplianceRuleAdmin)
except admin.sites.AlreadyRegistered:
    pass
