import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carrega .env local se existir (no Railway as variáveis vêm direto do painel)
load_dotenv(BASE_DIR / '.env', override=False)

SECRET_KEY = os.getenv("SECRET_KEY", "chave-de-emergencia-insegura")
DEBUG = str(os.getenv("DEBUG", "True")).strip().lower() == "true"

ALLOWED_HOSTS = ['*']

CSRF_TRUSTED_ORIGINS = [
    'https://varejoboost.up.railway.app',
    'https://*.up.railway.app',
    'https://*.pythonanywhere.com',
]

# Reconhece HTTPS atrás do proxy reverso do Railway
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'inventario',
    'rest_framework',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'inventario.middleware.ControleModulosMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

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
                'inventario.context_processors.configuracoes_globais',
            ],
        },
    },
]

# ==========================================
# BANCOS SQLITE (BLINDADOS PARA VOLUME /data)
# ==========================================
DB_DIR = Path(os.getenv('DB_DIR', BASE_DIR / 'dados'))
DB_DIR.mkdir(parents=True, exist_ok=True)

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DB_DIR / 'jb_tintas.db',
        'OPTIONS': {
            'timeout': 20,
        },
    },
    'tintometrico_db': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DB_DIR / 'banco_tintometrico.db',
        'OPTIONS': {
            'timeout': 20,
        },
    },
    'rh_db': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DB_DIR / 'banco_rh.db',
        'OPTIONS': {
            'timeout': 20,
        },
    }
}

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True
ROOT_URLCONF = 'jb_sistema.urls'
WSGI_APPLICATION = 'jb_sistema.wsgi.application'

STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('MEDIA_ROOT', BASE_DIR / 'media'))
DATABASE_ROUTERS = ['jb_sistema.db_router.TintometricoRouter']
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10240
LOGIN_URL = 'login'

# ==========================================
# INTEGRAÇÃO FISCAL E CRIPTOGRAFIA MESTRA
# ==========================================
NOTAAS_API_KEY = os.getenv('NOTAAS_API_KEY', '').strip()
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '').strip()
NFE_AMBIENTE = int(os.getenv('NFE_AMBIENTE', 2))
CRYPTOGRAPHY_KEY = os.getenv('CRYPTOGRAPHY_KEY', 'chave-criptografia-emergencia-muito-secreta-!')

# ==========================================
# CONFIGURAÇÕES DE SEGURANÇA E SESSÃO
# ==========================================
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_AGE = 28800
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
