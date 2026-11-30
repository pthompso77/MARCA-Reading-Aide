"""MARCA: Flask application factory."""

import hmac
import logging
import os
from hashlib import sha1

from flask import Flask, abort, request, session

from marca.config import Config

log = logging.getLogger(__name__)


def _configure_logging(level):
    """Log to stderr (collected by Docker / the process manager) unless the
    host application has already configured logging."""
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
        )


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config is not None:
        app.config.from_mapping(test_config)
    if isinstance(app.config["SECRET_KEY"], str):
        app.config["SECRET_KEY"] = app.config["SECRET_KEY"].encode()

    _configure_logging(app.config["LOG_LEVEL"])
    if app.config["SECRET_KEY"] == b"dev" and not (app.debug or app.testing):
        log.warning("MARCA_SECRET_KEY is not set; using the insecure development key")

    from . import api, auth, db, documents

    db.init_app(app)  # teardown handler and the `flask db` migration commands
    app.register_blueprint(auth.bp)
    app.register_blueprint(api.bp)
    app.register_blueprint(documents.bp)
    app.add_url_rule("/", endpoint="index")

    @app.template_global("csrf_token")
    def csrf_token():
        """Token derived from a random per-session value."""
        if "_csrf_token" not in session:
            session["_csrf_token"] = os.urandom(128)
        return hmac.new(
            app.secret_key, session["_csrf_token"], digestmod=sha1
        ).hexdigest()

    @app.before_request
    def check_csrf_token():
        """Checks that token is correct on state-changing requests, aborting if not.
        Forms send it as the csrf_token field; fetch() calls as an X-CSRFToken header.
        """
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return
        token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        if token is None:
            log.warning("Expected CSRF Token: not present")
            abort(400)
        if not hmac.compare_digest(token, csrf_token()):
            log.warning("CSRF Token incorrect")
            abort(400)

    return app
