from django.utils import timezone
from django.db.models import Q, Count
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    User, ProductionException, ProductionLine, CapaAction,
    ActionTask, FileRecord, AuditLog
)
from .serializers import (
    UserSerializer, LoginSerializer, ProductionLineSerializer,
    ProductionExceptionSerializer, ProductionExceptionDetailSerializer,
    CapaActionSerializer, ActionTaskSerializer, ActionTaskDetailSerializer,
    FileRecordSerializer, AuditLogSerializer, StatisticsSerializer,
    FileUploadSerializer
)
from .services import (
    ExceptionService, TaskService, MockFileProvider,
    CAPAStateMachineError, AuditService
)


def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data
        tokens = get_tokens_for_user(user)
        user_serializer = UserSerializer(user)
        return Response({
            'token': tokens['access'],
            'refresh': tokens['refresh'],
            'user': user_serializer.data
        })


class CurrentUserView(APIView):
    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class ProductionLineViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ProductionLine.objects.all()
    serializer_class = ProductionLineSerializer
    permission_classes = [permissions.IsAuthenticated]


class ProductionExceptionViewSet(viewsets.ModelViewSet):
    queryset = ProductionException.objects.select_related(
        'production_line', 'reported_by'
    ).prefetch_related('action_tasks').all()
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.action in ['retrieve', 'create']:
            return ProductionExceptionDetailSerializer
        return ProductionExceptionSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        status_filter = self.request.query_params.get('status')
        if status_filter:
            statuses = status_filter.split(',')
            queryset = queryset.filter(status__in=statuses)
        
        role = self.request.user.role
        if role == 'operator':
            queryset = queryset.filter(reported_by=self.request.user)
        elif role == 'responsible_person':
            queryset = queryset.filter(
                action_tasks__assigned_to=self.request.user
            ).distinct()
        
        return queryset

    def create(self, request, *args, **kwargs):
        try:
            production_line = ProductionLine.objects.get(id=request.data.get('production_line'))
            exception = ExceptionService.report_exception(
                title=request.data.get('title'),
                description=request.data.get('description'),
                production_line=production_line,
                defect_type=request.data.get('defect_type'),
                reported_by=request.user,
                part_no=request.data.get('part_no'),
                part_name=request.data.get('part_name'),
                defect_qty=int(request.data.get('defect_qty', 1))
            )
            serializer = self.get_serializer(exception)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except ProductionLine.DoesNotExist:
            return Response(
                {'error': '产线不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance.can_modify():
            return Response(
                {'error': '已关闭的异常无法修改'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=['post'])
    def start_actioning(self, request, pk=None):
        exception = self.get_object()
        try:
            exception = ExceptionService.start_actioning(exception, request.user)
            serializer = self.get_serializer(exception)
            return Response(serializer.data)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def submit_for_verification(self, request, pk=None):
        exception = self.get_object()
        try:
            exception = ExceptionService.submit_for_verification(exception, request.user)
            serializer = self.get_serializer(exception)
            return Response(serializer.data)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        exception = self.get_object()
        comment = request.data.get('comment', '')
        try:
            exception = ExceptionService.close_exception(exception, request.user, comment)
            serializer = self.get_serializer(exception)
            return Response(serializer.data)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        exception = self.get_object()
        comment = request.data.get('comment', '')
        try:
            exception = ExceptionService.reject_verification(exception, request.user, comment)
            serializer = self.get_serializer(exception)
            return Response(serializer.data)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class CapaActionViewSet(viewsets.ModelViewSet):
    queryset = CapaAction.objects.select_related(
        'exception', 'created_by'
    ).prefetch_related('tasks').all()
    serializer_class = CapaActionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = super().get_queryset()
        exception_id = self.request.query_params.get('exception_id')
        if exception_id:
            queryset = queryset.filter(exception_id=exception_id)
        return queryset

    def create(self, request, *args, **kwargs):
        try:
            exception = ProductionException.objects.get(id=request.data.get('exception'))
            if not exception.can_modify():
                return Response(
                    {'error': '已关闭的异常无法创建整改措施'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            capa_action = CapaAction.objects.create(
                exception=exception,
                action_type=request.data.get('action_type', 'correction'),
                description=request.data.get('description'),
                root_cause=request.data.get('root_cause'),
                created_by=request.user
            )
            
            AuditService.log(
                exception=exception,
                action='create',
                model_name='CapaAction',
                object_id=capa_action.id,
                user=request.user,
                new_value=f"CAPA措施: {capa_action.description[:50]}",
                detail="创建CAPA整改措施"
            )
            
            serializer = self.get_serializer(capa_action)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except ProductionException.DoesNotExist:
            return Response(
                {'error': '异常不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )


class ActionTaskViewSet(viewsets.ModelViewSet):
    queryset = ActionTask.objects.select_related(
        'capa_action', 'exception', 'assigned_to'
    ).prefetch_related('evidences').all()
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ActionTaskDetailSerializer
        return ActionTaskSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        exception_id = self.request.query_params.get('exception_id')
        capa_action_id = self.request.query_params.get('capa_action_id')
        status_filter = self.request.query_params.get('status')
        assigned_to_me = self.request.query_params.get('assigned_to_me')
        
        if exception_id:
            queryset = queryset.filter(exception_id=exception_id)
        if capa_action_id:
            queryset = queryset.filter(capa_action_id=capa_action_id)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if assigned_to_me == 'true':
            queryset = queryset.filter(assigned_to=self.request.user)
        
        return queryset

    def create(self, request, *args, **kwargs):
        try:
            capa_action = CapaAction.objects.get(id=request.data.get('capa_action'))
            assigned_to = User.objects.get(id=request.data.get('assigned_to'))
            
            from dateutil.parser import parse
            deadline = parse(request.data.get('deadline'))
            
            task = TaskService.create_task(
                capa_action=capa_action,
                title=request.data.get('title'),
                description=request.data.get('description'),
                deadline=deadline,
                assigned_to=assigned_to,
                created_by=request.user
            )
            
            serializer = self.get_serializer(task)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except CapaAction.DoesNotExist:
            return Response(
                {'error': 'CAPA措施不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except User.DoesNotExist:
            return Response(
                {'error': '责任人不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        task = self.get_object()
        completion_note = request.data.get('completion_note', '')
        try:
            task = TaskService.complete_task(task, request.user, completion_note)
            serializer = self.get_serializer(task)
            return Response(serializer.data)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def add_evidence(self, request, pk=None):
        task = self.get_object()
        serializer = FileUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            file_record = TaskService.add_task_evidence(
                task=task,
                file_name=serializer.validated_data['file_name'],
                file_size=serializer.validated_data.get('file_size', 0),
                file_type=serializer.validated_data.get('file_type'),
                user=request.user
            )
            file_serializer = FileRecordSerializer(file_record)
            return Response(file_serializer.data, status=status.HTTP_201_CREATED)
        except CAPAStateMachineError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditLog.objects.select_related('exception', 'operated_by').all()
    serializer_class = AuditLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = super().get_queryset()
        exception_id = self.request.query_params.get('exception_id')
        if exception_id:
            queryset = queryset.filter(exception_id=exception_id)
        return queryset


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def statistics_view(request):
    today = timezone.now().date()
    
    data = {
        'total_exceptions': ProductionException.objects.count(),
        'status_reported': ProductionException.objects.filter(status='reported').count(),
        'status_actioning': ProductionException.objects.filter(status='actioning').count(),
        'status_verifying': ProductionException.objects.filter(status='verifying').count(),
        'status_closed': ProductionException.objects.filter(status='closed').count(),
        'today_reported': ProductionException.objects.filter(
            reported_at__date=today
        ).count(),
        'today_closed': ProductionException.objects.filter(
            status='closed',
            updated_at__date=today
        ).count(),
    }
    
    serializer = StatisticsSerializer(data=data)
    serializer.is_valid()
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([permissions.AllowAny])
def health_check_view(request):
    return Response({
        'status': 'healthy',
        'timestamp': timezone.now().isoformat(),
        'service': 'CAPA Backend API'
    })


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def mock_file_upload_view(request):
    serializer = FileUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    
    task = None
    exception = None
    
    task_id = serializer.validated_data.get('task_id')
    exception_id = serializer.validated_data.get('exception_id')
    
    if task_id:
        try:
            task = ActionTask.objects.get(id=task_id)
            if task.exception.status == 'closed':
                return Response(
                    {'error': '已关闭异常的任务无法上传文件'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except ActionTask.DoesNotExist:
            return Response(
                {'error': '任务不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    if exception_id:
        try:
            exception = ProductionException.objects.get(id=exception_id)
            if exception.status == 'closed':
                return Response(
                    {'error': '已关闭的异常无法上传文件'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except ProductionException.DoesNotExist:
            return Response(
                {'error': '异常不存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    file_record = MockFileProvider.create_file_record(
        file_name=serializer.validated_data['file_name'],
        file_size=serializer.validated_data.get('file_size', 0),
        file_type=serializer.validated_data.get('file_type'),
        uploaded_by=request.user,
        task=task,
        exception=exception
    )
    
    if task:
        AuditService.log(
            exception=task.exception,
            action='create',
            model_name='FileRecord',
            object_id=file_record.id,
            user=request.user,
            new_value=f"文件: {file_record.file_name}",
            detail=f"为任务上传文件"
        )
    
    file_serializer = FileRecordSerializer(file_record)
    return Response(file_serializer.data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def users_list_view(request):
    role = request.query_params.get('role')
    users = User.objects.all()
    if role:
        users = users.filter(role=role)
    serializer = UserSerializer(users, many=True)
    return Response(serializer.data)
