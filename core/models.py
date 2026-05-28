from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

ROLE_CHOICES = [
    ('operator', '操作员'),
    ('quality_engineer', '质量工程师'),
    ('responsible_person', '责任人'),
    ('quality_manager', '质量经理'),
]

EXCEPTION_STATUS_CHOICES = [
    ('reported', '已上报'),
    ('actioning', '整改中'),
    ('verifying', '验证中'),
    ('closed', '已关闭'),
]

TASK_STATUS_CHOICES = [
    ('pending', '待执行'),
    ('in_progress', '执行中'),
    ('completed', '已完成'),
]

VERIFICATION_RESULT_CHOICES = [
    ('approved', '验证通过'),
    ('rejected', '验证驳回'),
]

class User(AbstractUser):
    role = models.CharField(max_length=50, choices=ROLE_CHOICES, default='operator')
    phone = models.CharField(max_length=20, blank=True, null=True)
    department = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        db_table = 'users'
        verbose_name = '用户'
        verbose_name_plural = '用户'

    def __str__(self):
        return f'{self.username} - {self.get_role_display()}'


class ProductionLine(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'production_lines'
        verbose_name = '产线'
        verbose_name_plural = '产线'

    def __str__(self):
        return self.name


class ProductionException(models.Model):
    exception_no = models.CharField(max_length=50, unique=True, verbose_name='异常编号')
    title = models.CharField(max_length=200, verbose_name='异常标题')
    description = models.TextField(verbose_name='异常描述')
    
    production_line = models.ForeignKey(ProductionLine, on_delete=models.PROTECT, verbose_name='产线')
    part_no = models.CharField(max_length=100, blank=True, null=True, verbose_name='零件号')
    part_name = models.CharField(max_length=100, blank=True, null=True, verbose_name='零件名称')
    defect_type = models.CharField(max_length=100, verbose_name='缺陷类型')
    defect_qty = models.IntegerField(default=1, verbose_name='缺陷数量')
    
    status = models.CharField(max_length=50, choices=EXCEPTION_STATUS_CHOICES, default='reported', verbose_name='状态')
    
    reported_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='reported_exceptions', verbose_name='上报人')
    reported_at = models.DateTimeField(auto_now_add=True, verbose_name='上报时间')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'production_exceptions'
        verbose_name = '生产异常'
        verbose_name_plural = '生产异常'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.exception_no} - {self.title}'

    def save(self, *args, **kwargs):
        if not self.exception_no:
            today = timezone.now().strftime('%Y%m%d')
            count = ProductionException.objects.filter(
                exception_no__startswith=f'EX-{today}'
            ).count() + 1
            self.exception_no = f'EX-{today}-{count:04d}'
        super().save(*args, **kwargs)

    def can_modify(self):
        return self.status != 'closed'

    def all_tasks_completed_with_evidence(self):
        tasks = self.action_tasks.all()
        if not tasks:
            return False
        return all(
            task.status == 'completed' and task.evidences.exists()
            for task in tasks
        )


ACTION_TYPE_CHOICES = [
    ('correction', '遏制措施'),
    ('corrective_action', '纠正措施'),
    ('preventive_action', '预防措施'),
]

class CapaAction(models.Model):
    exception = models.ForeignKey(ProductionException, on_delete=models.CASCADE, related_name='capa_actions', verbose_name='关联异常')
    action_type = models.CharField(max_length=50, choices=ACTION_TYPE_CHOICES, default='correction', verbose_name='措施类型')
    description = models.TextField(verbose_name='措施描述')
    root_cause = models.TextField(blank=True, null=True, verbose_name='根本原因')
    
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='created_actions', verbose_name='创建人')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'capa_actions'
        verbose_name = 'CAPA措施'
        verbose_name_plural = 'CAPA措施'

    def __str__(self):
        return f'{self.get_action_type_display()} - {self.description[:50]}'


class ActionTask(models.Model):
    capa_action = models.ForeignKey(CapaAction, on_delete=models.CASCADE, related_name='tasks', verbose_name='关联措施')
    exception = models.ForeignKey(ProductionException, on_delete=models.CASCADE, related_name='action_tasks', verbose_name='关联异常')
    
    title = models.CharField(max_length=200, verbose_name='任务标题')
    description = models.TextField(verbose_name='任务描述')
    deadline = models.DateTimeField(verbose_name='截止时间')
    
    assigned_to = models.ForeignKey(User, on_delete=models.PROTECT, related_name='assigned_tasks', verbose_name='责任人')
    status = models.CharField(max_length=50, choices=TASK_STATUS_CHOICES, default='pending', verbose_name='状态')
    
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    completion_note = models.TextField(blank=True, null=True, verbose_name='完成说明')
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'action_tasks'
        verbose_name = '整改任务'
        verbose_name_plural = '整改任务'
        ordering = ['deadline']

    def __str__(self):
        return self.title


class FileRecord(models.Model):
    task = models.ForeignKey(ActionTask, on_delete=models.CASCADE, related_name='evidences', null=True, blank=True, verbose_name='关联任务')
    exception = models.ForeignKey(ProductionException, on_delete=models.CASCADE, related_name='attachments', null=True, blank=True, verbose_name='关联异常')
    
    file_name = models.CharField(max_length=255, verbose_name='文件名')
    mock_url = models.CharField(max_length=500, verbose_name='Mock存储URL')
    file_size = models.IntegerField(default=0, verbose_name='文件大小')
    file_type = models.CharField(max_length=100, blank=True, null=True, verbose_name='文件类型')
    
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='uploaded_files', verbose_name='上传人')
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='上传时间')

    class Meta:
        db_table = 'file_records'
        verbose_name = '文件记录'
        verbose_name_plural = '文件记录'

    def __str__(self):
        return self.file_name


class VerificationRecord(models.Model):
    exception = models.ForeignKey(ProductionException, on_delete=models.CASCADE, related_name='verifications', verbose_name='关联异常')
    result = models.CharField(max_length=50, choices=VERIFICATION_RESULT_CHOICES, verbose_name='验证结果')
    comment = models.TextField(verbose_name='验证意见')
    
    verified_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='verifications', verbose_name='验证人')
    verified_at = models.DateTimeField(auto_now_add=True, verbose_name='验证时间')
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'verification_records'
        verbose_name = '验证记录'
        verbose_name_plural = '验证记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_result_display()} - {self.exception.exception_no}'


class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('create', '创建'),
        ('update', '更新'),
        ('status_change', '状态变更'),
        ('delete', '删除'),
        ('verify', '验证'),
        ('close', '关闭'),
    ]
    
    exception = models.ForeignKey(ProductionException, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs', verbose_name='关联异常')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES, verbose_name='操作类型')
    model_name = models.CharField(max_length=100, verbose_name='操作对象')
    object_id = models.IntegerField(null=True, blank=True, verbose_name='对象ID')
    
    old_value = models.TextField(blank=True, null=True, verbose_name='原值')
    new_value = models.TextField(blank=True, null=True, verbose_name='新值')
    detail = models.TextField(blank=True, null=True, verbose_name='详细信息')
    
    operated_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='audit_logs', verbose_name='操作人')
    operated_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')

    class Meta:
        db_table = 'audit_logs'
        verbose_name = '审计日志'
        verbose_name_plural = '审计日志'
        ordering = ['-operated_at']

    def __str__(self):
        return f'{self.get_action_display()} - {self.model_name} by {self.operated_by}'
