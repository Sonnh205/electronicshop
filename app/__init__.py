import os
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import Config
from app.core.exceptions import AppException


# ============================================================
# Khởi tạo extension (chưa gắn app — init trong create_app)
# ============================================================
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri=Config.RATELIMIT_STORAGE_URI,
)


# ============================================================
# APP FACTORY
# ============================================================
def create_app():
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(Config)

    # Đảm bảo thư mục upload tồn tại
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ---- Extensions ----
    limiter.init_app(app)

    # ---- Đăng ký toàn bộ blueprint ----
    _register_blueprints(app)

    # ---- Routes cấp app ----
    @app.route("/")
    def index():
        from flask import redirect, session, url_for

        role = session.get("role")
        if role == "manager":
            return redirect(url_for("manager.dashboard"))
        if role == "sales":
            from app.modules.staff_dashboard_service import StaffDashboardService

            return render_template(
                "pages/sales_home.html",
                **StaffDashboardService().sales_overview(),
            )
        if role == "cskh":
            from app.modules.staff_dashboard_service import StaffDashboardService

            return render_template(
                "pages/cskh_home.html",
                **StaffDashboardService().cskh_overview(),
            )
        if role == "admin":
            return redirect(url_for("admin.users"))

        from app.modules.catalog.service import CatalogService
        svc = CatalogService()
        latest_products = svc.home_products("newest", 100)
        return render_template(
            "pages/home.html",
            featured_products=svc.home_products("featured", 10),
            sale_products=[product for product in latest_products
                           if product.get("promotion_name")][:10],
            new_products=latest_products[:10],
        )

    @app.route("/image/banner.jpg")
    def home_banner():
        return send_from_directory(
            os.path.join(app.root_path, "..", "image"),
            "banner.jpg",
        )

    @app.route("/healthz")
    def healthz():
        return jsonify({"status": "ok"})

    # ---- Error handlers ----
    _register_error_handlers(app)

    # ---- Security headers ----
    _register_security_headers(app)

    # ---- Context processors ----
    _register_context_processors(app)

    # ---- Jinja filters ----
    _register_jinja_filters(app)

    return app


# ============================================================
# BLUEPRINTS
# ============================================================
def _register_blueprints(app):
    from app.modules.auth import bp as auth_bp
    from app.modules.catalog import bp as catalog_bp
    from app.modules.search import bp as search_bp
    from app.modules.cart import bp as cart_bp
    from app.modules.order import bp as order_bp
    from app.modules.payment import bp as payment_bp
    from app.modules.inventory import bp as inventory_bp
    from app.modules.shipping import bp as shipping_bp
    from app.modules.warranty import bp as warranty_bp
    from app.modules.promotion import bp as promotion_bp
    from app.modules.customer import bp as customer_bp
    from app.modules.report import bp as report_bp
    from app.modules.notifications import bp as notifications_bp
    from app.modules.admin import bp as admin_bp
    from app.modules.recommendation import bp as reco_bp
    from app.modules.manager import bp as manager_bp

    app.register_blueprint(auth_bp,        url_prefix="/auth")
    app.register_blueprint(catalog_bp,     url_prefix="/catalog")
    app.register_blueprint(search_bp,      url_prefix="/search")
    app.register_blueprint(cart_bp,        url_prefix="/cart")
    app.register_blueprint(order_bp,       url_prefix="/order")
    app.register_blueprint(payment_bp,     url_prefix="/payment")
    app.register_blueprint(inventory_bp,   url_prefix="/inventory")
    app.register_blueprint(shipping_bp,    url_prefix="/shipping")
    app.register_blueprint(warranty_bp,    url_prefix="/warranty")
    app.register_blueprint(promotion_bp,   url_prefix="/promotion")
    app.register_blueprint(customer_bp,    url_prefix="/customer")
    app.register_blueprint(report_bp,      url_prefix="/report")
    app.register_blueprint(notifications_bp, url_prefix="/notifications")
    app.register_blueprint(admin_bp,       url_prefix="/admin")
    app.register_blueprint(reco_bp,        url_prefix="/recommend")
    app.register_blueprint(manager_bp,     url_prefix="/manager")


# ============================================================
# ERROR HANDLERS
# ============================================================
def _register_error_handlers(app):
    def _wants_json():
        return (
            request.path.startswith("/api/")
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or (request.accept_mimetypes.best == "application/json")
        )

    @app.errorhandler(AppException)
    def handle_app_exc(e):
        if _wants_json():
            return jsonify({"message": e.message, "code": e.code}), e.code
        return render_template("pages/error.html", code=e.code, msg=e.message), e.code

    @app.errorhandler(400)
    def bad_request(e):
        if _wants_json():
            return jsonify({"message": "Yêu cầu không hợp lệ", "code": 400}), 400
        return render_template("pages/error.html",
                               code=400, msg="Yêu cầu không hợp lệ"), 400

    @app.errorhandler(401)
    def unauthorized(e):
        if _wants_json():
            return jsonify({"message": "Chưa đăng nhập", "code": 401}), 401
        from flask import redirect, url_for
        return redirect(url_for("auth.login"))

    @app.errorhandler(403)
    def forbidden(e):
        if _wants_json():
            return jsonify({"message": "Không có quyền truy cập", "code": 403}), 403
        return render_template("pages/error.html",
                               code=403, msg="Không có quyền truy cập"), 403

    @app.errorhandler(404)
    def notfound(e):
        if _wants_json():
            return jsonify({"message": "Không tìm thấy", "code": 404}), 404
        return render_template("pages/error.html",
                               code=404, msg="Trang không tồn tại"), 404

    @app.errorhandler(422)
    def unprocessable(e):
        if _wants_json():
            return jsonify({"message": "Dữ liệu không hợp lệ", "code": 422}), 422
        return render_template("pages/error.html",
                               code=422, msg="Dữ liệu không hợp lệ"), 422

    @app.errorhandler(429)
    def ratelimit_exceeded(e):
        msg = getattr(e, "description", None) or "Quá nhiều yêu cầu. Vui lòng thử lại sau."
        if _wants_json():
            return jsonify({"message": msg, "code": 429}), 429
        return render_template("pages/error.html", code=429, msg=msg), 429

    @app.errorhandler(500)
    def server_error(e):
        if _wants_json():
            return jsonify({"message": "Lỗi máy chủ", "code": 500}), 500
        return render_template("pages/error.html",
                               code=500, msg="Lỗi máy chủ nội bộ"), 500


# ============================================================
# SECURITY HEADERS
# ============================================================
def _register_security_headers(app):
    @app.after_request
    def add_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resp.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        # Bỏ comment khi chạy HTTPS production
        # resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp


# ============================================================
# CONTEXT PROCESSORS
# ============================================================
def _register_context_processors(app):
    @app.context_processor
    def inject_globals():
        from flask import session
        from datetime import datetime
        role = session.get("role")
        nav_categories = []
        if role in (None, "customer"):
            from app.modules.search.service import SearchService

            categories = SearchService().list_categories()
            categories_by_id = {
                category["id"]: {**category, "children": []}
                for category in categories
            }
            for category in categories:
                parent = categories_by_id.get(category.get("parent_id"))
                if parent:
                    parent["children"].append(categories_by_id[category["id"]])
                else:
                    nav_categories.append(categories_by_id[category["id"]])

        return {
            "now": datetime.now,
            "current_year": datetime.now().year,
            "nav_categories": nav_categories,
            "session_user": {
                "id": session.get("user_id"),
                "username": session.get("username"),
                "role": role,
                "department": session.get("department"),
            } if session.get("user_id") else None,
        }


# ============================================================
# JINJA FILTERS
# ============================================================
def _register_jinja_filters(app):
    @app.template_filter("vnd")
    def vnd_filter(value):
        try:
            return f"{int(float(value or 0)):,}".replace(",", ".") + " đ"
        except (TypeError, ValueError):
            return "0 đ"

    @app.template_filter("short_id")
    def short_id_filter(value):
        try:
            return f"#{int(value):06d}"
        except (TypeError, ValueError):
            return value

    @app.template_filter("truncate_words")
    def truncate_words_filter(text, count=20):
        if not text:
            return ""
        words = str(text).split()
        if len(words) <= count:
            return text
        return " ".join(words[:count]) + "…"