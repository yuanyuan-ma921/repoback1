from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'production-lines', views.ProductionLineViewSet, basename='production-line')
router.register(r'exceptions', views.ProductionExceptionViewSet, basename='exception')
router.register(r'capa-actions', views.CapaActionViewSet, basename='capa-action')
router.register(r'tasks', views.ActionTaskViewSet, basename='task')
router.register(r'audit-logs', views.AuditLogViewSet, basename='audit-log')

urlpatterns = [
    path('login/', views.LoginView.as_view(), name='login'),
    path('me/', views.CurrentUserView.as_view(), name='current-user'),
    path('users/', views.users_list_view, name='users-list'),
    path('statistics/', views.statistics_view, name='statistics'),
    path('health/', views.health_check_view, name='health-check'),
    path('file-upload/', views.mock_file_upload_view, name='file-upload'),
    path('', include(router.urls)),
]
