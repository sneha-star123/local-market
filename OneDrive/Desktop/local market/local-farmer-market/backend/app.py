"""Main Flask application factory and server entry point."""

import os
import sys
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config.db import close_db, get_active_db_engine, init_db, load_env_file, resolve_db_engine, resolve_db_path
from middleware.authMiddleware import ensure_csrf_token, verify_csrf_request
from routes.adminRoutes import admin_bp
from routes.authRoutes import auth_bp
from routes.cartRoutes import cart_bp
from routes.contactRoutes import contact_bp
from routes.customerRoutes import customer_bp
from routes.deliveryRoutes import delivery_bp
from routes.farmerRoutes import farmer_bp
from routes.messageRoutes import message_bp
from routes.orderRoutes import order_bp
from routes.passwordRoutes import password_bp
from routes.predictionRoutes import prediction_bp
from routes.productRoutes import product_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Local Farmer Market Flask application."""
    load_env_file(BACKEND_DIR / ".env")
    load_env_file(PROJECT_ROOT / ".env")

    frontend_dir = PROJECT_ROOT / "frontend"
    upload_dir = PROJECT_ROOT / "uploads" / "products"

    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")

    app.config.update(
        ENV=os.environ.get("FLASK_ENV", "development"),
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-local-farmer-market-secret-key-change-me"),
        DATABASE_PATH=str(resolve_db_path()),
        UPLOAD_FOLDER=str(upload_dir),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # 5 MB upload limit
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        DISABLE_CSRF=False,
    )

    if test_config:
        app.config.update(test_config)

    if app.config.get("TESTING") and "DB_ENGINE_ACTIVE" not in app.config:
        app.config["DB_ENGINE_ACTIVE"] = "sqlite"
    elif "DB_ENGINE_ACTIVE" not in app.config:
        app.config["DB_ENGINE_ACTIVE"] = resolve_db_engine()

    upload_dir.mkdir(parents=True, exist_ok=True)
    init_db(
        app.config["DATABASE_PATH"],
        seed=not app.config.get("SKIP_SEED", False),
        engine=app.config["DB_ENGINE_ACTIVE"],
    )

    app.teardown_appcontext(close_db)

    @app.before_request
    def csrf_protect():
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not verify_csrf_request():
                return jsonify({
                    "success": False,
                    "error": "Invalid or missing CSRF token. Please refresh the page and try again.",
                }), 403

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return response

    # Register API blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(farmer_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(delivery_bp)
    app.register_blueprint(password_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(contact_bp)
    app.register_blueprint(message_bp)

    @app.route("/api/health", methods=["GET"])
    def health_check():
        ensure_csrf_token()
        return jsonify({
            "success": True,
            "status": "healthy",
            "service": "Local Farmer Market API",
            "db_engine": get_active_db_engine(),
        })

    @app.route("/uploads/products/<path:filename>")
    def serve_uploaded_product_image(filename: str):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.route("/")
    def serve_index():
        return send_from_directory(str(frontend_dir), "index.html")

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "API endpoint not found."}), 404
        return send_from_directory(str(frontend_dir), "index.html"), 404

    return app


if __name__ == "__main__":
    application = create_app()
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    application.run(host="127.0.0.1", port=port, debug=debug)
