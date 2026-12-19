import os
from pathlib import Path
from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
HOST = os.getenv("RENDER_EXTERNAL_HOSTNAME")
SECRET_KEY = os.environ["SECRET_KEY"] if HOST else os.getenv("SECRET_KEY") or get_random_secret_key()
ALLOWED_HOSTS = [HOST] if HOST else ["localhost", "127.0.0.1", "[::1]"]
ROOT_URLCONF = "alphalens.urls"
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{"BACKEND":"django.template.backends.django.DjangoTemplates", "DIRS":[BASE_DIR]}]
DATA_UPLOAD_MAX_MEMORY_SIZE = 4_000_000
CSRF_COOKIE_SECURE = bool(HOST)
if HOST:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
