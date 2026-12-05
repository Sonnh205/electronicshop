from flask import request, redirect, url_for, session, flash, render_template
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException
from app.modules.auth.repository import AuthRepository
from app.modules.cart.service import CartService
from . import bp
from .service import PromotionService

svc = PromotionService()


@bp.route("/vouchers")
@require_role("customer")
def customer_vouchers():
    customer_id = session["user_id"]
    cart_items = CartService().get_items(customer_id)
    cart_subtotal = sum(
        float(item["price"]) * item["qty"] for item in cart_items
    )
    return render_template(
        "promotion/customer_vouchers.html",
        vouchers=svc.list_available_vouchers(customer_id),
        cart_subtotal=cart_subtotal,
    )


@bp.route("/manage")
@require_role("cskh", "manager")
@require_permission("promotion.propose", "report.view")
def manage():
    permissions = {
        row["code"]
        for row in AuthRepository().get_user_permissions(session["user_id"])
    }
    is_manager = session.get("role") == "manager"
    return render_template(
        "promotion/manage.html",
        promotions=svc.list_promotions(),
        categories=svc.list_categories(),
        vouchers=svc.list_vouchers()
        if is_manager or "voucher.manage" in permissions else [],
        can_manage_vouchers="voucher.manage" in permissions,
        read_only=is_manager,
    )


@bp.route("/manage", methods=["POST"])
@require_role("cskh")
@require_permission("promotion.propose")
def create_promotion():
    try:
        svc.create_promotion(
            request.form.get("name", ""),
            request.form.get("scope", ""),
            request.form.get("rule", ""),
            request.form.get("budget", ""),
            request.form.get("start_at", ""),
            request.form.get("end_at", ""),
            request.form.get("category_id"),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã tạo chương trình khuyến mãi.", "success")
    return redirect(url_for("promotion.manage"))


@bp.route("/vouchers", methods=["POST"])
@require_role("cskh")
@require_permission("voucher.manage")
def create_voucher():
    try:
        svc.create_voucher(
            request.form.get("code", ""),
            request.form.get("type", ""),
            request.form.get("value", ""),
            request.form.get("min_order", ""),
            request.form.get("max_uses", ""),
            request.form.get("start_at", ""),
            request.form.get("end_at", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã tạo mã giảm giá.", "success")
    return redirect(url_for("promotion.manage"))