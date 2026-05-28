from django.utils import timezone
from django.db import transaction
from .models import (
    ProductionException, ActionTask, VerificationRecord,
    AuditLog, FileRecord, CapaAction, User
)


class CAPAStateMachineError(Exception):
    pass


class CAPAStateMachine:
    STATUS_FLOW = {
        'reported': ['actioning'],
        'actioning': ['verifying'],
        'verifying': ['closed', 'actioning'],
        'closed': [],
    }

    @classmethod
    def can_transition(cls, current_status: str, target_status: str) -> bool:
        return target_status in cls.STATUS_FLOW.get(current_status, [])

    @classmethod
    def validate_transition(cls, exception: ProductionException, target_status: str, user: User) -> None:
        if not exception.can_modify():
            raise CAPAStateMachineError("已关闭的异常无法修改状态")

        if not cls.can_transition(exception.status, target_status):
            raise CAPAStateMachineError(
                f"无法从状态 '{exception.get_status_display()}' 流转到 '{target_status}'"
            )

        if target_status == 'actioning':
            if user.role not in ['quality_engineer', 'quality_manager']:
                raise CAPAStateMachineError("只有质量工程师或质量经理可以启动整改")
        
        if target_status == 'verifying':
            if user.role not in ['quality_engineer', 'quality_manager']:
                raise CAPAStateMachineError("只有质量工程师或质量经理可以提交验证")
            if not exception.all_tasks_completed_with_evidence():
                raise CAPAStateMachineError("存在未完成或未提交证据的整改任务，无法进入验证阶段")

        if target_status == 'closed':
            if user.role != 'quality_manager':
                raise CAPAStateMachineError("只有质量经理可以关闭异常")


class AuditService:
    @staticmethod
    def log(
        exception: ProductionException = None,
        action: str = 'update',
        model_name: str = 'Unknown',
        object_id: int = None,
        user: User = None,
        old_value: str = None,
        new_value: str = None,
        detail: str = None
    ) -> AuditLog:
        return AuditLog.objects.create(
            exception=exception,
            action=action,
            model_name=model_name,
            object_id=object_id,
            old_value=old_value,
            new_value=new_value,
            detail=detail,
            operated_by=user
        )

    @staticmethod
    def log_status_change(
        exception: ProductionException,
        old_status: str,
        new_status: str,
        user: User,
        detail: str = None
    ) -> AuditLog:
        return AuditLog.objects.create(
            exception=exception,
            action='status_change',
            model_name='ProductionException',
            object_id=exception.id,
            old_value=old_status,
            new_value=new_status,
            detail=detail or f"状态从 {old_status} 变更为 {new_status}",
            operated_by=user
        )


class MockFileProvider:
    @staticmethod
    def generate_mock_url(file_name: str) -> str:
        import uuid
        ext = file_name.split('.')[-1].lower() if '.' in file_name else 'bin'
        mock_id = str(uuid.uuid4())[:8]
        return f"/mock-files/{mock_id}/{file_name}"

    @staticmethod
    def create_file_record(
        file_name: str,
        file_size: int = 0,
        file_type: str = None,
        uploaded_by: User = None,
        task: ActionTask = None,
        exception: ProductionException = None
    ) -> FileRecord:
        mock_url = MockFileProvider.generate_mock_url(file_name)
        return FileRecord.objects.create(
            file_name=file_name,
            mock_url=mock_url,
            file_size=file_size,
            file_type=file_type,
            uploaded_by=uploaded_by,
            task=task,
            exception=exception
        )


class ExceptionService:
    @staticmethod
    @transaction.atomic
    def report_exception(
        title: str,
        description: str,
        production_line,
        defect_type: str,
        reported_by: User,
        part_no: str = None,
        part_name: str = None,
        defect_qty: int = 1
    ) -> ProductionException:
        exception = ProductionException.objects.create(
            title=title,
            description=description,
            production_line=production_line,
            defect_type=defect_type,
            defect_qty=defect_qty,
            part_no=part_no,
            part_name=part_name,
            reported_by=reported_by,
            status='reported'
        )
        
        AuditService.log(
            exception=exception,
            action='create',
            model_name='ProductionException',
            object_id=exception.id,
            user=reported_by,
            new_value=f"异常: {exception.title}",
            detail="操作员上报生产异常"
        )
        
        return exception

    @staticmethod
    @transaction.atomic
    def start_actioning(exception: ProductionException, user: User) -> ProductionException:
        CAPAStateMachine.validate_transition(exception, 'actioning', user)
        
        old_status = exception.status
        exception.status = 'actioning'
        exception.save()
        
        AuditService.log_status_change(
            exception=exception,
            old_status=old_status,
            new_status='actioning',
            user=user,
            detail="质量工程师启动整改流程"
        )
        
        return exception

    @staticmethod
    @transaction.atomic
    def submit_for_verification(exception: ProductionException, user: User) -> ProductionException:
        CAPAStateMachine.validate_transition(exception, 'verifying', user)
        
        old_status = exception.status
        exception.status = 'verifying'
        exception.save()
        
        AuditService.log_status_change(
            exception=exception,
            old_status=old_status,
            new_status='verifying',
            user=user,
            detail="整改任务全部完成并提交验证"
        )
        
        return exception

    @staticmethod
    @transaction.atomic
    def close_exception(exception: ProductionException, user: User, comment: str) -> ProductionException:
        CAPAStateMachine.validate_transition(exception, 'closed', user)
        
        old_status = exception.status
        exception.status = 'closed'
        exception.save()
        
        VerificationRecord.objects.create(
            exception=exception,
            result='approved',
            comment=comment,
            verified_by=user
        )
        
        AuditService.log_status_change(
            exception=exception,
            old_status=old_status,
            new_status='closed',
            user=user,
            detail=f"质量经理验证通过并关闭异常: {comment}"
        )
        
        return exception

    @staticmethod
    @transaction.atomic
    def reject_verification(exception: ProductionException, user: User, comment: str) -> ProductionException:
        if exception.status != 'verifying':
            raise CAPAStateMachineError("只有验证中的异常可以被驳回")
        
        if user.role not in ['quality_manager', 'quality_engineer']:
            raise CAPAStateMachineError("只有质量经理或质量工程师可以驳回验证")
        
        old_status = exception.status
        exception.status = 'actioning'
        exception.save()
        
        VerificationRecord.objects.create(
            exception=exception,
            result='rejected',
            comment=comment,
            verified_by=user
        )
        
        AuditService.log_status_change(
            exception=exception,
            old_status=old_status,
            new_status='actioning',
            user=user,
            detail=f"验证被驳回，返回整改阶段: {comment}"
        )
        
        return exception


class TaskService:
    @staticmethod
    @transaction.atomic
    def create_task(
        capa_action: CapaAction,
        title: str,
        description: str,
        deadline,
        assigned_to: User,
        created_by: User
    ) -> ActionTask:
        exception = capa_action.exception
        
        if exception.status == 'closed':
            raise CAPAStateMachineError("已关闭的异常无法创建任务")
        
        task = ActionTask.objects.create(
            capa_action=capa_action,
            exception=exception,
            title=title,
            description=description,
            deadline=deadline,
            assigned_to=assigned_to,
            status='pending'
        )
        
        AuditService.log(
            exception=exception,
            action='create',
            model_name='ActionTask',
            object_id=task.id,
            user=created_by,
            new_value=f"任务: {task.title}",
            detail="创建整改任务"
        )
        
        return task

    @staticmethod
    @transaction.atomic
    def complete_task(
        task: ActionTask,
        user: User,
        completion_note: str = None
    ) -> ActionTask:
        if task.exception.status == 'closed':
            raise CAPAStateMachineError("已关闭异常的任务无法修改")
        
        if task.status == 'completed':
            raise CAPAStateMachineError("任务已完成，无需重复提交")
        
        task.status = 'completed'
        task.completed_at = timezone.now()
        task.completion_note = completion_note
        task.save()
        
        AuditService.log(
            exception=task.exception,
            action='update',
            model_name='ActionTask',
            object_id=task.id,
            user=user,
            old_value='pending/in_progress',
            new_value='completed',
            detail=f"任务完成: {completion_note or '无备注'}"
        )
        
        return task

    @staticmethod
    @transaction.atomic
    def add_task_evidence(
        task: ActionTask,
        file_name: str,
        file_size: int,
        file_type: str,
        user: User
    ) -> FileRecord:
        if task.exception.status == 'closed':
            raise CAPAStateMachineError("已关闭异常的任务无法添加证据")
        
        file_record = MockFileProvider.create_file_record(
            file_name=file_name,
            file_size=file_size,
            file_type=file_type,
            uploaded_by=user,
            task=task
        )
        
        AuditService.log(
            exception=task.exception,
            action='create',
            model_name='FileRecord',
            object_id=file_record.id,
            user=user,
            new_value=f"文件: {file_name}",
            detail=f"为任务 '{task.title}' 上传证据文件"
        )
        
        return file_record
