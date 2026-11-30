"""Application settings, read from MARCA_* environment variables.

The defaults match the local Docker setup in compose.yaml and are for
development only; see .env.example for the full list.
"""

import os


def _env(name, default):
    return os.environ.get(f"MARCA_{name}", default)


class Config:
    # sessions and CSRF tokens are signed with this; set it in any real deployment
    SECRET_KEY = _env("SECRET_KEY", "dev")
    CSRF_ENABLED = True

    # MySQL connection
    DB_HOST = _env("DB_HOST", "127.0.0.1")
    DB_PORT = int(_env("DB_PORT", "3306"))
    DB_USER = _env("DB_USER", "root")
    DB_PASSWORD = _env("DB_PASSWORD", "marcadev")
    DB_NAME = _env("DB_NAME", "pthompsoDB")

    LOG_LEVEL = _env("LOG_LEVEL", "INFO")
