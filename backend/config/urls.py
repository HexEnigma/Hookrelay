from django.contrib import admin
from django.urls import include, path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.core import demo_sink
from apps.core.spa import spa_index
from apps.core.views import health
from apps.ingestion.views import ingest

urlpatterns = [
    path('admin/', admin.site.urls),
    path('hooks/<str:token>/', ingest, name='ingest'),
    path('demo-sink/ok/', demo_sink.ok),
    path('demo-sink/always-fails/', demo_sink.always_fails),
    path('demo-sink/unauthorized/', demo_sink.unauthorized),
    path('demo-sink/flaky/', demo_sink.flaky),
    path('api/v1/health/', health, name='health'),
    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.projects.urls')),
    path('api/v1/', include('apps.events.urls')),
    path('api/v1/', include('apps.audit.urls')),
    path('api/v1/', include('apps.diagnosis.urls')),
    path('api/v1/', include('apps.feedback.urls')),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='docs'),
    # Everything else is the React app (it handles its own routes).
    re_path(r'^(?!(?:api|hooks|admin|static|demo-sink)/).*$', spa_index),
]

handler404 = 'apps.core.views.json_not_found'
handler500 = 'apps.core.views.json_server_error'
