"""Application factory and shared setup."""
import os

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from app import db
from app.config import Config
from app.routes.api import api


def create_app():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    static_dir = os.path.join(base, "app", "static")
    template_dir = os.path.join(base, "app", "templates")
    app = Flask(
        __name__,
        static_folder=static_dir,
        static_url_path="/static",
        template_folder=template_dir,
    )
    app.config["SECRET_KEY"] = Config.SECRET_KEY
    app.config["JSON_SORT_KEYS"] = False
    from uuid import UUID
    _orig_default = app.json.default
    def _json_default(obj):
        if isinstance(obj, UUID):
            return str(obj)
        return _orig_default(obj)
    app.json.default = _json_default
    app.register_blueprint(api)

    db.init_db()

    @app.get("/")
    def index():
        return send_from_directory(template_dir, "index.html")

    @app.get("/<path:path>")
    def spa(path):
        if path.startswith("api/"):
            return jsonify({"error": "not found"}), 404
        return send_from_directory(template_dir, "index.html")

    @app.after_request
    def cache_static(resp):
        if request.path.startswith("/static/"):
            resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.errorhandler(HTTPException)
    def on_http_error(exc):
        if request.path.startswith("/api/"):
            return jsonify({"error": exc.description or exc.name}), exc.code
        return exc

    @app.errorhandler(Exception)
    def on_error(exc):
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(exc) or "Server error"}), 500

    return app
