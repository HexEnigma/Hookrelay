import logging

logger = logging.getLogger(__name__)


def enqueue_diagnosis(diagnosis_id):
    try:
        from .tasks import run_diagnosis

        run_diagnosis.apply_async(args=[str(diagnosis_id)], retry=False)
    except Exception:
        logger.warning('Could not enqueue diagnosis %s.', diagnosis_id, exc_info=True)
