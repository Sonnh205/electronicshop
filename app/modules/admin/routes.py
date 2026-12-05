from flask import render_template, request, redirect, url_for, session, flash
from app.core.decorators import require_permission
from app.core.exceptions import AppException
from . import bp
from .service import AdminService

svc = AdminService()


@bp.route("/users")
@require_permission("user.manage")
def users():
    users = svc.list_users()
    return render_template(
        "admin/users.html",
        users=users,
        account_stats={
            "total": len(users),
            "active": sum(user["status"] == "active" for user in users),
            "inactive": sum(user["status"] != "active" for user in users),
        },
    )


@bp.route("/users/new", methods=["GET", "POST"])
@require_permission("user.manage")
def create_user():
    roles = svc.list_roles()
    if request.method == "POST":
        try:
            svc.create_user(
                request.form.get("username", ""),
                request.form.get("password", ""),
                request.form.get("full_name", ""),
                request.form.get("email", ""),
                request.form.get("phone", ""),
                request.form.get("role_code", ""),
                session["user_id"],
            )
        except AppException as exc:
            flash(exc.message, "danger")
        else:
            flash("Đã tạo tài khoản mới.", "success")
            return redirect(url_for("admin.users"))
    return render_template("admin/user_form.html", user=None, roles=roles)


@bp.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@require_permission("user.manage")
def edit_user(user_id):
    user = svc.get_user(user_id)
    if request.method == "POST":
        try:
            svc.update_user(
                user_id,
                request.form.get("full_name", ""),
                request.form.get("email", ""),
                request.form.get("phone", ""),
                request.form.get("status", ""),
                session["user_id"],
                request.form.get("password", "") or None,
            )
        except AppException as exc:
            flash(exc.message, "danger")
        else:
            flash("Đã cập nhật tài khoản.", "success")
            return redirect(url_for("admin.users"))
        user = svc.get_user(user_id)
    return render_template("admin/user_form.html", user=user, roles=[])


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@require_permission("user.manage")
def delete_user(user_id):
    try:
        svc.deactivate_user(user_id, session["user_id"])
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash(
            "Đã vô hiệu hóa tài khoản. Dữ liệu đơn hàng và lịch sử được giữ lại.",
            "success",
        )
    return redirect(url_for("admin.users"))