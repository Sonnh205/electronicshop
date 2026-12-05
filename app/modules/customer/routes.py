from flask import flash, redirect, render_template, request, session, url_for
from app.core.decorators import require_role, require_permission
from app.core.exceptions import AppException
from . import bp
from .service import CustomerService

svc = CustomerService()


@bp.route("/profile")
@require_role("customer", "admin", "manager", "sales", "cskh")
def profile():
    c = svc.profile(session["user_id"])
    return render_template("customer/profile.html", c=c)


@bp.route("/profile/update", methods=["POST"])
@require_role("customer", "admin", "manager", "sales", "cskh")
def update_profile():
    try:
        svc.update_account(
            session["user_id"],
            request.form.get("full_name", ""),
            request.form.get("email", ""),
            request.form.get("phone", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        session["full_name"] = request.form.get("full_name", "").strip()
        flash("Đã cập nhật thông tin tài khoản.", "success")
    return redirect(url_for("customer.profile"))


@bp.route("/support", methods=["GET", "POST"])
@require_role("customer")
def support():
    if request.method == "POST":
        try:
            order_id = request.form.get("order_id", "").strip()
            svc.create_support_ticket(
                session["user_id"],
                request.form.get("subject", ""),
                request.form.get("content", ""),
                int(order_id) if order_id else None,
            )
        except (AppException, ValueError) as exc:
            message = exc.message if isinstance(exc, AppException) else "Mã đơn hàng không hợp lệ"
            flash(message, "danger")
        else:
            flash("Đã gửi yêu cầu hỗ trợ.", "success")
        return redirect(url_for("customer.support"))

    return render_template(
        "customer/support.html",
        tickets=svc.support_tickets(session["user_id"]),
    )


@bp.route("/support/manage")
@require_role("cskh", "manager")
@require_permission("support.manage", "report.view")
def support_manage():
    return render_template(
        "customer/support_manage.html",
        tickets=svc.support_queue(),
    )


@bp.route("/manage")
@require_role("cskh")
@require_permission("customer.manage")
def manage_customers():
    return render_template(
        "customer/manage.html",
        customers=svc.list_customers(),
    )


@bp.route("/support/manage/<int:ticket_id>", methods=["POST"])
@require_role("cskh")
@require_permission("support.manage")
def update_support(ticket_id):
    try:
        svc.update_support_ticket(
            ticket_id,
            request.form.get("status", ""),
            session["user_id"],
        )
    except AppException as exc:
        message = exc.message
        flash(message, "danger")
    else:
        flash("Đã cập nhật yêu cầu hỗ trợ.", "success")
    return redirect(url_for("customer.support_manage"))