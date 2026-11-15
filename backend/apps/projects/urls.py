from django.urls import path

from .views import (
    EndpointDetailView,
    ProjectDetailView,
    ProjectEndpointsView,
    ProjectListCreateView,
    RotateSecretsView,
)

urlpatterns = [
    path('projects/', ProjectListCreateView.as_view(), name='project-list'),
    path('projects/<uuid:pk>/', ProjectDetailView.as_view(), name='project-detail'),
    path('projects/<uuid:project_id>/endpoints/', ProjectEndpointsView.as_view(), name='endpoint-list'),
    path('endpoints/<uuid:pk>/', EndpointDetailView.as_view(), name='endpoint-detail'),
    path('endpoints/<uuid:pk>/rotate-secrets/', RotateSecretsView.as_view(), name='endpoint-rotate'),
]
