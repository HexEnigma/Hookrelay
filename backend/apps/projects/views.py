import secrets

from django.db.models import Count
from rest_framework import generics, serializers, status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.crypto import encrypt

from .models import Endpoint, Project
from .serializers import EndpointSerializer, ProjectSerializer


class ResultsListMixin:
    """Small lists return {'results': [...]} with no cursor (API Contract v1)."""

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return Response({'results': self.get_serializer(queryset, many=True).data})


def _owned_projects(user):
    # Every project query starts here, so one user can never reach another user's rows.
    return Project.objects.filter(owner=user).annotate(endpoint_count=Count('endpoints'))


class ProjectListCreateView(ResultsListMixin, generics.ListCreateAPIView):
    serializer_class = ProjectSerializer

    def get_queryset(self):
        return _owned_projects(self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return _owned_projects(self.request.user)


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
        serializer.save(project=project)
        data = dict(serializer.data)
        data['secrets'] = serializer.revealed_secrets
        return Response(data, status=status.HTTP_201_CREATED)


class EndpointDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EndpointSerializer
    http_method_names = ['get', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        return Endpoint.objects.filter(project__owner=self.request.user)

    def perform_update(self, serializer):
        serializer.save()
        self._revealed = serializer.revealed_secrets

    def update(self, request, *args, **kwargs):
        response = super().update(request, *args, **kwargs)
        if getattr(self, '_revealed', None):
            response.data = {**response.data, 'secrets': self._revealed}
        return response


class RotateSecretsView(APIView):
    def post(self, request, pk):
        endpoint = get_object_or_404(Endpoint, pk=pk, project__owner=request.user)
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
        return Response({'secret': secret})
