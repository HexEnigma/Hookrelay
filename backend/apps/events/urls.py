from django.urls import path

from .views import EventAttemptsView, EventDetailView, EventListView, ReplayView

urlpatterns = [
    path('projects/<uuid:project_id>/events/', EventListView.as_view(), name='event-list'),
    path('events/<uuid:pk>/', EventDetailView.as_view(), name='event-detail'),
    path('events/<uuid:pk>/attempts/', EventAttemptsView.as_view(), name='event-attempts'),
    path('events/<uuid:pk>/replay/', ReplayView.as_view(), name='event-replay'),
]
