from django.urls import path

from .views import DiagnosisView

urlpatterns = [
    path('events/<uuid:pk>/diagnosis/', DiagnosisView.as_view(), name='event-diagnosis'),
]
