from celery import shared_task

from .engine import due_event_ids, run_delivery
from .enqueue import enqueue_delivery


@shared_task(name='delivery.deliver_event', ignore_result=True)
def deliver_event(event_id):
    run_delivery(event_id)


@shared_task(name='delivery.sweep_due_events', ignore_result=True)
def sweep_due_events():
    """Runs every 30 s. This is what makes delivery survive a dead queue or a crashed worker."""
    event_ids = due_event_ids()
    for event_id in event_ids:
        enqueue_delivery(event_id)
    return len(event_ids)
