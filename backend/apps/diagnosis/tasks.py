from celery import shared_task

from .models import AIDiagnosis
from .service import run


@shared_task(name='diagnosis.run_diagnosis', ignore_result=True)
def run_diagnosis(diagnosis_id):
    diagnosis = AIDiagnosis.objects.select_related('event__endpoint').filter(
        pk=diagnosis_id, status=AIDiagnosis.Status.PENDING
    ).first()
    if diagnosis is not None:
        run(diagnosis)
