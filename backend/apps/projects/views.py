import secrets
from datetime import timedelta

from django.db.models import Count, IntegerField, OuterRef, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import generics, serializers, status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record_audit
from apps.core.crypto import encrypt
from apps.events.models import Event

from .models import Endpoint, Project
from .serializers import EndpointSerializer, ProjectSerializer


class ResultsListMixin:
    """Small lists return {'results': [...]} with no cursor (API Contract v1)."""

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return Response({'results': self.get_serializer(queryset, many=True).data})


def _events_last_day(status_value=None):
    since = timezone.now() - timedelta(hours=24)
    events = Event.objects.filter(project=OuterRef('pk'), received_at__gte=since)
    if status_value:
        events = events.filter(status=status_value)
    counted = events.order_by().values('project').annotate(n=Count('pk')).values('n')
    return Coalesce(Subquery(counted, output_field=IntegerField()), 0)


def _owned_projects(user):
    # Every project query starts here, so one user can never reach another user's rows.
    return Project.objects.filter(owner=user).annotate(
        endpoint_count=Count('endpoints', distinct=True),
        events_24h=_events_last_day(),
        failed_24h=_events_last_day(Event.Status.FAILED),
    )


class ProjectListCreateView(ResultsListMixin, generics.ListCreateAPIView):
    serializer_class = ProjectSerializer

    def get_queryset(self):
        return _owned_projects(self.request.user)

    def perform_create(self, serializer):
        project = serializer.save(owner=self.request.user)
        record_audit(
            self.request.user, 'project.created', project=project, target_type='project',
            target_id=project.pk, metadata={'name': project.name}, request=self.request,
        )


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return _owned_projects(self.request.user)

    def perform_update(self, serializer):
        project = serializer.save()
        record_audit(
            self.request.user, 'project.updated', project=project, target_type='project',
            target_id=project.pk, metadata={'fields': sorted(serializer.validated_data)}, request=self.request,
        )

    def perform_destroy(self, instance):
        # The project row is about to disappear, so the entry keeps its name and id in the metadata.
        record_audit(
            self.request.user, 'project.deleted', project=None, target_type='project',
            target_id=instance.pk, metadata={'name': instance.name}, request=self.request,
        )
        instance.delete()


class ProjectEndpointsView(ResultsListMixin, generics.ListCreateAPIView):
    serializer_class = EndpointSerializer

    def get_project(self):
        return get_object_or_404(Project, pk=self.kwargs['project_id'], owner=self.request.user)

    def get_queryset(self):
        return Endpoint.objects.filter(project=self.get_project())

    def create(self, request, *args, **kwargs):
        project = self.get_project()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        endpoint = serializer.save(project=project)
        record_audit(
            request.user, 'endpoint.created', project=project, target_type='endpoint',
            target_id=endpoint.pk, metadata={'name': endpoint.name, 'provider': endpoint.provider}, request=request,
        )
        data = dict(serializer.data)
        data['secrets'] = serializer.revealed_secrets
        return Response(data, status=status.HTTP_201_CREATED)


class EndpointDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EndpointSerializer
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return Endpoint.objects.filter(project__owner=self.request.user).select_related('project')

    def perform_update(self, serializer):
        endpoint = serializer.save()
        self._revealed = serializer.revealed_secrets
        record_audit(
            self.request.user, 'endpoint.updated', project=endpoint.project, target_type='endpoint',
            target_id=endpoint.pk, metadata={'fields': sorted(serializer.validated_data)}, request=self.request,
        )

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        if getattr(self, '_revealed', None):
            response.data = {**response.data, 'secrets': self._revealed}
        return response

    def perform_destroy(self, instance):
        record_audit(
            self.request.user, 'endpoint.deleted', project=instance.project, target_type='endpoint',
            target_id=instance.pk, metadata={'name': instance.name}, request=self.request,
        )
        instance.delete()


class RotateSecretsView(APIView):
    def post(self, request, pk):
        endpoint = get_object_or_404(
            Endpoint.objects.select_related('project'), pk=pk, project__owner=request.user
        )
        which = request.data.get('which')
        if which == 'outbound':
            secret = 'whsec_' + secrets.token_urlsafe(32)
            endpoint.outbound_signing_secret_enc = encrypt(secret)
            update_fields = ['outbound_signing_secret_enc', 'updated_at']
        elif which == 'inbound':
            if endpoint.verification_mode != Endpoint.VerificationMode.GENERIC_HMAC:
                raise serializers.ValidationError(
                    {'which': ['Inbound secrets can only be rotated for generic HMAC endpoints.']}
                )
            secret = secrets.token_urlsafe(32)
            endpoint.inbound_secret_enc = encrypt(secret)
            update_fields = ['inbound_secret_enc', 'updated_at']
        else:
            raise serializers.ValidationError({'which': ['Must be inbound or outbound.']})
        endpoint.save(update_fields=update_fields)
        record_audit(
            request.user, 'endpoint.secret_rotated', project=endpoint.project, target_type='endpoint',
            target_id=endpoint.pk, metadata={'which': which}, request=request,
        )
        return Response({'secret': secret})
