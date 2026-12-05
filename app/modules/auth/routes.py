from flask import (render_template, request, redirect, url_for,
                   session, flash, current_app)
from app import limiter
from . import bp
from .service import AuthService

auth_svc = AuthService()


def _client_ip():
    fwd = request.headers.get("X-Forwarded-For")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.remote_addr or "0.0.0.0"


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit(
    lambda: current_app.config["RATELIMIT_LOGIN"],
    methods=["POST"],
    error_message="Quá nhiều lần thử đăng nhập. Vui lòng chờ 15 phút rồi thử lại.",
)
def login():
    if request.method == "POST":
        try:
            user = auth_svc.authenticate(
                request.form.get("username", ""),
                request.form.get("password", ""),
                ip=_client_ip(),
                user_agent=request.headers.get("User-Agent"),
            )
        except Exception as e:
            flash(str(e), "danger")
            return render_template("auth/login.html")

        if not user:
            flash("Sai tài khoản hoặc mật khẩu", "danger")
            return render_template("auth/login.html")

        # ⬇️ LƯU SESSION AN TOÀN (Không còn lỗi KeyError)
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]

        # Sử dụng .get() để tránh lỗi KeyError nếu user không có role
        session["role"] = user.get("role") or "customer"
        session["department"] = user.get("department")

        flash(f"Chào {user['username']}", "success")

        return redirect(url_for("index"))

    return render_template("auth/login.html")


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit(lambda: current_app.config["RATELIMIT_REGISTER"])
def register():
    if request.method == "POST":
        try:
            auth_svc.register(
                username=request.form.get("username", ""),
                password=request.form.get("password", ""),
                confirm_password=request.form.get("confirm_password", ""),
                full_name=request.form.get("full_name", ""),
                email=request.form.get("email", ""),
            )
            flash("Đăng ký thành công! Vui lòng đăng nhập.", "success")
            return redirect(url_for("auth.login"))
        except Exception as e:
            flash(str(e), "danger")
    return render_template("auth/register.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))