from .models import AuditLog


from apps.core.network import client_ip

def record_audit(user, action, project=None, target_type='', target_id='', metadata=None, request=None):
    return AuditLog.objects.create(
        user=user,
        project=project,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        metadata=metadata or {},
        ip=client_ip(request) if request is not None else None,
    )
