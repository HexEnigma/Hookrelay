import json
import logging

from django.utils import timezone

from .models import AIDiagnosis
from .prompt import build_payload, validate_result
from .providers import ProviderError, get_provider
from .rules import MAX_ATTEMPTS_SENT, analyse, rule_based_result

logger = logging.getLogger(__name__)


def run(diagnosis):
    """Produce the diagnosis. Whatever happens with the provider, the user gets a useful answer."""
    event = diagnosis.event
    attempts = list(event.attempts.all())
    analysis = analyse(attempts)
    provider = get_provider()

    result, source, provider_name, model = None, AIDiagnosis.Source.RULES, 'rules', ''
    tokens_in = tokens_out = None
    diagnosis.error_message = ''
    if provider is not None:
        payload = build_payload(event, attempts, analysis)
        diagnosis.input_chars = len(json.dumps(payload))
        try:
            raw, tokens_in, tokens_out = provider.diagnose(payload)
            valid = {attempt.attempt_number for attempt in attempts[-MAX_ATTEMPTS_SENT:]}
            result = validate_result(raw, valid)
            source, provider_name, model = AIDiagnosis.Source.LLM, 'openai_compatible', provider.model
        except (ProviderError, ValueError) as exc:
            logger.warning('AI diagnosis for event %s fell back to rules: %s', event.pk, exc)
            diagnosis.error_message = str(exc)[:300]
    if result is None:
        result = rule_based_result(attempts, analysis)

    diagnosis.result = result
    diagnosis.source = source
    diagnosis.provider = provider_name
    diagnosis.model = model
    diagnosis.input_tokens = tokens_in
    diagnosis.output_tokens = tokens_out
    diagnosis.failure_class = analysis['failure_class']
    diagnosis.status = AIDiagnosis.Status.READY
    diagnosis.completed_at = timezone.now()
    diagnosis.save()
    return diagnosis
