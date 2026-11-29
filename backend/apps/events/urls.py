from django.urls import path

from .views import EventAttemptsView, EventDetailView, EventListView, ReplayView, SendTestView

urlpatterns = [
    path('projects/<uuid:project_id>/events/', EventListView.as_view(), name='event-list'),
    path('events/<uuid:pk>/', EventDetailView.as_view(), name='event-detail'),
    path('events/<uuid:pk>/attempts/', EventAttemptsView.as_view(), name='event-attempts'),
    path('events/<uuid:pk>/replay/', ReplayView.as_view(), name='event-replay'),
    path('endpoints/<uuid:pk>/send-test/', SendTestView.as_view(), name='endpoint-send-test'),
]
