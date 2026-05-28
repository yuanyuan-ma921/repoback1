from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, ProductionLine, ProductionException, CapaAction,
    ActionTask, FileRecord, VerificationRecord, AuditLog
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ['username', 'email', 'first_name', 'last_name', 'role', 'is_staff']
    list_filter = ['role', 'is_staff', 'is_active']
    fieldsets = BaseUserAdmin.fieldsets + (
        (None, {'fields': ('role', 'phone', 'department')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        (None, {'fields': ('role', 'phone', 'department')}),
    )
    search_fields = ['username', 'first_name', 'last_name', 'email']


@admin.register(ProductionLine)
class ProductionLineAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'created_at']
    search_fields = ['name', 'code']


@admin.register(ProductionException)
class ProductionExceptionAdmin(admin.ModelAdmin):
    list_display = ['exception_no', 'title', 'status', 'production_line', 'reported_by', 'reported_at']
    list_filter = ['status', 'production_line', 'defect_type']
    search_fields = ['exception_no', 'title', 'description']
    readonly_fields = ['exception_no', 'reported_at', 'created_at', 'updated_at']
    date_hierarchy = 'reported_at'


@admin.register(CapaAction)
class CapaActionAdmin(admin.ModelAdmin):
    list_display = ['id', 'action_type', 'exception', 'created_by', 'created_at']
    list_filter = ['action_type']
    search_fields = ['description', 'root_cause']


@admin.register(ActionTask)
class ActionTaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'exception', 'assigned_to', 'deadline', 'created_at']
    list_filter = ['status']
    search_fields = ['title', 'description']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(FileRecord)
class FileRecordAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'task', 'exception', 'uploaded_by', 'uploaded_at']
    search_fields = ['file_name']
    readonly_fields = ['uploaded_at']


@admin.register(VerificationRecord)
class VerificationRecordAdmin(admin.ModelAdmin):
    list_display = ['exception', 'result', 'verified_by', 'verified_at']
    list_filter = ['result']
    search_fields = ['comment']
    readonly_fields = ['verified_at']


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['action', 'model_name', 'exception', 'operated_by', 'operated_at']
    list_filter = ['action', 'model_name']
    search_fields = ['detail', 'old_value', 'new_value']
    readonly_fields = ['operated_at']
    date_hierarchy = 'operated_at'
