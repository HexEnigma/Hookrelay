import json
import re
import time

import httpx
from django.conf import settings

from .prompt import SYSTEM_PROMPT

RETRY_DELAY_SECONDS = 1.0


class ProviderError(Exception):
    pass


def extract_json(text):
    """Models often wrap JSON in code fences or add a sentence; take the outermost object."""
    text = (text or '').strip()
    text = re.sub(r'^```(?:json)?|```$', '', text, flags=re.IGNORECASE | re.MULTILINE).strip()
    start, end = text.find('{'), text.rfind('}')
    if start == -1 or end <= start:
        raise ProviderError('the answer contains no JSON object')
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        raise ProviderError('the answer is not valid JSON')


class OpenAICompatibleProvider:
    def __init__(self, base_url, api_key, model, timeout):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def diagnose(self, payload):
        """Returns (parsed_json, input_tokens, output_tokens). Raises ProviderError on any problem."""
        body = {
            'model': self.model,
            'temperature': 0.2,
            'max_tokens': 700,
            'messages': [
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user', 'content': json.dumps(payload)},
            ],
        }
        headers = {'Content-Type': 'application/json'}
        if self.api_key:
            headers['Authorization'] = 'Bearer ' + self.api_key  # the key stays on the server
        last_error = ProviderError('no attempt was made')
        for _ in range(2):  # one retry for rate limits and server errors
            try:
                response = httpx.post(
                    self.base_url + '/chat/completions', json=body, headers=headers,
                    timeout=self.timeout, trust_env=False,
                )
            except httpx.HTTPError as exc:
                last_error = ProviderError('the provider could not be reached (' + type(exc).__name__ + ')')
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            if response.status_code == 429 or response.status_code >= 500:
                last_error = ProviderError('the provider answered %d' % response.status_code)
                time.sleep(RETRY_DELAY_SECONDS)
                continue
            if response.status_code != 200:
                raise ProviderError('the provider answered %d' % response.status_code)
            return self._parse(response)
        raise last_error

    def _parse(self, response):
        try:
            data = response.json()
            content = data['choices'][0]['message']['content']
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderError('unexpected response shape')
        usage = data.get('usage') or {}
        tokens_in, tokens_out = usage.get('prompt_tokens'), usage.get('completion_tokens')
        return (
            extract_json(content),
            tokens_in if isinstance(tokens_in, int) else None,
            tokens_out if isinstance(tokens_out, int) else None,
        )


def get_provider():
    """None means: use the rule-based explanations only (the default, free, always available)."""
    if settings.AI_PROVIDER == 'openai_compatible' and settings.AI_BASE_URL and settings.AI_MODEL:
        return OpenAICompatibleProvider(
            settings.AI_BASE_URL, settings.AI_API_KEY, settings.AI_MODEL, settings.AI_TIMEOUT_SECONDS
        )
    return None
