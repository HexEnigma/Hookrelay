import logging

logger = logging.getLogger(__name__)


def enqueue_delivery(event_id):
    """Wake a worker for this event. Best effort by design: the event is already safe in
    PostgreSQL, so if the broker is down the periodic sweeper will still deliver it."""
    try:
        from .tasks import deliver_event

        deliver_event.apply_async(args=[str(event_id)], retry=False)
    except Exception:
        logger.warning('Could not enqueue delivery for event %s; the sweeper will pick it up.', event_id, exc_info=True)
