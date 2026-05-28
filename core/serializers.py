from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import (
    User, ProductionException, ProductionLine, CapaAction,
    ActionTask, FileRecord, VerificationRecord, AuditLog
)


class UserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'role', 'role_display', 'phone', 'department']
        read_only_fields = ['id', 'username']


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()

    def validate(self, data):
        user = authenticate(username=data['username'], password=data['password'])
        if user and user.is_active:
            return user
        raise serializers.ValidationError('用户名或密码错误')


class ProductionLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductionLine
        fields = ['id', 'name', 'code', 'description']


class FileRecordSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)
    
    class Meta:
        model = FileRecord
        fields = ['id', 'file_name', 'mock_url', 'file_size', 'file_type', 'uploaded_by', 'uploaded_by_name', 'uploaded_at']
        read_only_fields = ['id', 'mock_url', 'uploaded_by', 'uploaded_by_name', 'uploaded_at']


class VerificationRecordSerializer(serializers.ModelSerializer):
    result_display = serializers.CharField(source='get_result_display', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.get_full_name', read_only=True)
    
    class Meta:
        model = VerificationRecord
        fields = ['id', 'result', 'result_display', 'comment', 'verified_by', 'verified_by_name', 'verified_at']
        read_only_fields = ['id', 'verified_by', 'verified_at']


class ActionTaskSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True)
    evidences = FileRecordSerializer(many=True, read_only=True)
    has_evidence = serializers.SerializerMethodField()
    
    class Meta:
        model = ActionTask
        fields = [
            'id', 'capa_action', 'exception', 'title', 'description', 
            'deadline', 'assigned_to', 'assigned_to_name', 'status', 
            'status_display', 'completed_at', 'completion_note', 
            'evidences', 'has_evidence', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'exception', 'status', 'completed_at', 'created_at', 'updated_at']
    
    def get_has_evidence(self, obj):
        return obj.evidences.exists()


class ActionTaskDetailSerializer(ActionTaskSerializer):
    pass


class CapaActionSerializer(serializers.ModelSerializer):
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    tasks = ActionTaskSerializer(many=True, read_only=True)
    
    class Meta:
        model = CapaAction
        fields = [
            'id', 'exception', 'action_type', 'action_type_display', 
            'description', 'root_cause', 'created_by', 'created_by_name', 
            'tasks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']


class ProductionExceptionSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    reported_by_name = serializers.CharField(source='reported_by.get_full_name', read_only=True)
    production_line_name = serializers.CharField(source='production_line.name', read_only=True)
    can_modify = serializers.SerializerMethodField()
    all_tasks_completed = serializers.SerializerMethodField()
    
    class Meta:
        model = ProductionException
        fields = [
            'id', 'exception_no', 'title', 'description', 'production_line',
            'production_line_name', 'part_no', 'part_name', 'defect_type',
            'defect_qty', 'status', 'status_display', 'reported_by', 
            'reported_by_name', 'reported_at', 'can_modify', 
            'all_tasks_completed', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'exception_no', 'status', 'reported_by', 'reported_at', 'created_at', 'updated_at']
    
    def get_can_modify(self, obj):
        return obj.can_modify()
    
    def get_all_tasks_completed(self, obj):
        return obj.all_tasks_completed_with_evidence()


class ProductionExceptionDetailSerializer(ProductionExceptionSerializer):
    capa_actions = CapaActionSerializer(many=True, read_only=True)
    verifications = VerificationRecordSerializer(many=True, read_only=True)
    attachments = FileRecordSerializer(many=True, read_only=True)
    action_tasks = ActionTaskSerializer(many=True, read_only=True)
    
    class Meta(ProductionExceptionSerializer.Meta):
        fields = ProductionExceptionSerializer.Meta.fields + [
            'capa_actions', 'verifications', 'attachments', 'action_tasks'
        ]


class AuditLogSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    operated_by_name = serializers.CharField(source='operated_by.get_full_name', read_only=True)
    exception_no = serializers.CharField(source='exception.exception_no', read_only=True, default=None)
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'exception', 'exception_no', 'action', 'action_display',
            'model_name', 'object_id', 'old_value', 'new_value', 'detail',
            'operated_by', 'operated_by_name', 'operated_at'
        ]
        read_only_fields = fields


class StatisticsSerializer(serializers.Serializer):
    total_exceptions = serializers.IntegerField()
    status_reported = serializers.IntegerField()
    status_actioning = serializers.IntegerField()
    status_verifying = serializers.IntegerField()
    status_closed = serializers.IntegerField()
    today_reported = serializers.IntegerField()
    today_closed = serializers.IntegerField()


class FileUploadSerializer(serializers.Serializer):
    file_name = serializers.CharField(max_length=255)
    file_size = serializers.IntegerField(default=0)
    file_type = serializers.CharField(max_length=100, required=False, allow_null=True)
    task_id = serializers.IntegerField(required=False, allow_null=True)
    exception_id = serializers.IntegerField(required=False, allow_null=True)
