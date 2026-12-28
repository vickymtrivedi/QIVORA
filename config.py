import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

DATABASE_PATH = os.path.join(BASE_DIR, "qivora.db")

SECRET_KEY = os.environ.get("QIVORA_SECRET_KEY", "change-this-secret-key")

ADMIN_USERNAME = os.environ.get("QIVORA_ADMIN_USERNAME", "vicky")
ADMIN_PASSWORD = os.environ.get("QIVORA_ADMIN_PASSWORD", "change-this-password")