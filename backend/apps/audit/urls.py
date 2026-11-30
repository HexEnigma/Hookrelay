from django.urls import path

from .views import AuditLogView

urlpatterns = [
    path('projects/<uuid:project_id>/audit-log/', AuditLogView.as_view(), name='audit-log'),
]
