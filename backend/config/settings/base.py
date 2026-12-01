from datetime import timedelta
from pathlib import Path

import environ

# backend/config/settings/base.py -> BASE_DIR is the backend folder
BASE_DIR = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BASE_DIR.parent

env = environ.Env()
env_file = REPO_ROOT / '.env'
if env_file.exists():
    environ.Env.read_env(env_file)

SECRET_KEY = env('DJANGO_SECRET_KEY')
DEBUG = env.bool('DJANGO_DEBUG', default=False)
ALLOWED_HOSTS = env.list('DJANGO_ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

# HookRelay settings
REDIS_URL = env('REDIS_URL', default='redis://localhost:6379/0')
FIELD_ENCRYPTION_KEY = env('FIELD_ENCRYPTION_KEY', default='')
PUBLIC_BASE_URL = env('PUBLIC_BASE_URL', default='http://localhost:5173')
ALLOW_PRIVATE_DESTINATIONS = env.bool('ALLOW_PRIVATE_DESTINATIONS', default=False)
AI_PROVIDER = env('AI_PROVIDER', default='mock')
MAX_BODY_BYTES = env.int('MAX_BODY_BYTES', default=262144)
COOKIE_SECURE = env.bool('COOKIE_SECURE', default=False)

TRUSTED_PROXY_COUNT = env.int('TRUSTED_PROXY_COUNT', default=0)  # 1 when Caddy sits in front
DEMO_SINK_ENABLED = env.bool('DEMO_SINK_ENABLED', default=False)
SPA_INDEX = BASE_DIR / 'spa' / 'index.html'  # the built React app inside the Docker image
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])
REFRESH_COOKIE_NAME = 'hr_refresh'
INGEST_RATE_PER_ENDPOINT = env.int('INGEST_RATE_PER_ENDPOINT', default=120)  # requests per minute
INGEST_RATE_PER_IP = env.int('INGEST_RATE_PER_IP', default=600)
# Django refuses to read request bodies larger than this (the ingestion view also checks explicitly).
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_BODY_BYTES

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'apps.core',
    'apps.accounts',
    'apps.projects',
    'apps.audit',
    'apps.events',
    'apps.delivery',
    'apps.diagnosis',
    'apps.feedback',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'apps.core.middleware.SecurityHeadersMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

DATABASES = {'default': env.db('DATABASE_URL')}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 10},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'NUM_PROXIES': TRUSTED_PROXY_COUNT,
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'EXCEPTION_HANDLER': 'apps.core.errors.api_exception_handler',
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.UserRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {'user': '120/min', 'auth': '10/min', 'replay': '10/min', 'send_test': '10/min'},
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    # We rotate refresh tokens ourselves in the refresh view (cookie based).
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': False,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'HookRelay API',
    'DESCRIPTION': 'Webhook delivery and event monitor with AI diagnosis.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
}

# ---- Celery (background work) ----
from celery.schedules import crontab  # noqa: E402

CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = None  # we never read task results; the database holds all state
CELERY_TASK_IGNORE_RESULT = True
CELERY_BROKER_CONNECTION_TIMEOUT = 1.0  # fail fast when Redis is down so ingestion stays quick
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 120
CELERY_BEAT_SCHEDULE = {
    'sweep-due-events': {'task': 'delivery.sweep_due_events', 'schedule': 30.0},
    'purge-old-events': {'task': 'events.purge_old_events', 'schedule': crontab(hour=3, minute=0)},
}

# ---- AI diagnosis ----
AI_BASE_URL = env('AI_BASE_URL', default='')
AI_API_KEY = env('AI_API_KEY', default='')
AI_MODEL = env('AI_MODEL', default='')
AI_DAILY_QUOTA = env.int('AI_DAILY_QUOTA', default=20)  # new diagnoses per user per 24 hours
AI_TIMEOUT_SECONDS = env.int('AI_TIMEOUT_SECONDS', default=20)

X_FRAME_OPTIONS = 'DENY'
SECURE_REFERRER_POLICY = 'same-origin'

