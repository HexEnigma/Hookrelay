from .models import AuditLog


def record_audit(user, action, project=None, target_type='', target_id='', metadata=None, request=None):
    return AuditLog.objects.create(
        user=user,
        project=project,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        metadata=metadata or {},
        ip=request.META.get('REMOTE_ADDR') if request is not None else None,
    )
