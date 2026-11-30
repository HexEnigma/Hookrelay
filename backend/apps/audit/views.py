from django.db.models import Q
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.cursor import decode_cursor, encode_cursor, parse_limit
from apps.projects.models import Project

from .models import AuditLog


class AuditLogView(APIView):
    def get(self, request, project_id):
        project = get_object_or_404(Project, pk=project_id, owner=request.user)
        limit = parse_limit(request.query_params)
        queryset = AuditLog.objects.filter(project=project).select_related('user')
        cursor = request.query_params.get('cursor')
        if cursor:
            stamp, identifier = decode_cursor(cursor)
            queryset = queryset.filter(Q(created_at__lt=stamp) | Q(created_at=stamp, id__lt=identifier))
        rows = list(queryset.order_by('-created_at', '-id')[: limit + 1])
        has_more = len(rows) > limit
        rows = rows[:limit]
        return Response({
            'results': [
                {
                    'id': str(row.id),
                    'action': row.action,
                    'target_type': row.target_type,
                    'target_id': row.target_id,
                    'actor_email': row.user.email if row.user else None,
                    'metadata': row.metadata,
                    'created_at': row.created_at,
                }
                for row in rows
            ],
            'next': encode_cursor(rows[-1].created_at, rows[-1].id) if has_more else None,
        })
