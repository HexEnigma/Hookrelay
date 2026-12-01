from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core.views import health
from apps.ingestion.views import ingest

urlpatterns = [
    path('admin/', admin.site.urls),
    path('hooks/<str:token>/', ingest, name='ingest'),
    path('api/v1/health/', health, name='health'),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.projects.urls')),
    path('api/v1/', include('apps.events.urls')),
    path('api/v1/', include('apps.audit.urls')),
    path('api/v1/', include('apps.diagnosis.urls')),
    path('api/v1/', include('apps.feedback.urls')),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='docs'),
]

handler404 = 'apps.core.views.json_not_found'
handler500 = 'apps.core.views.json_server_error'
