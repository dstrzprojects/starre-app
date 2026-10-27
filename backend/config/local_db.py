from .settings import *

# Skopiuj do .env. Ustaw własne wartości i nie publikuj tego pliku.
DJANGO_ALLOWED_HOSTS=['*']
POSTGRES_DB='starre'
POSTGRES_USER='piotrek'
POSTGRES_HOST='localhost'
POSTGRES_PORT=5432
POSTGRES_PASSWORD=''

DATABASES['default'] = {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': POSTGRES_DB,
    'USER': POSTGRES_USER,
    'PASSWORD': POSTGRES_PASSWORD,
    'HOST': POSTGRES_HOST,
    'PORT': POSTGRES_PORT,
}
