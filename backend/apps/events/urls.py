from django.urls import path

from .dashboard import SummaryView, TimeseriesView
from .views import EventAttemptsView, EventDetailView, EventListView, ReplayView, SendTestView

urlpatterns = [
    path('projects/<uuid:project_id>/events/', EventListView.as_view(), name='event-list'),
    path('projects/<uuid:project_id>/dashboard/summary/', SummaryView.as_view(), name='dashboard-summary'),
    path('projects/<uuid:project_id>/dashboard/timeseries/', TimeseriesView.as_view(), name='dashboard-timeseries'),
    path('events/<uuid:pk>/', EventDetailView.as_view(), name='event-detail'),
    path('events/<uuid:pk>/attempts/', EventAttemptsView.as_view(), name='event-attempts'),
    path('events/<uuid:pk>/replay/', ReplayView.as_view(), name='event-replay'),
    path('endpoints/<uuid:pk>/send-test/', SendTestView.as_view(), name='endpoint-send-test'),
]
