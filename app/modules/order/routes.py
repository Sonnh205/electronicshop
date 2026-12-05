from flask import (current_app, render_template, request, redirect, url_for,
                   session, flash)
from mysql.connector.errors import Error as MySQLConnectorError
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException
from app.modules.auth.repository import AuthRepository
from app.modules.cart.service import CartService
from app.modules.payment.service import PaymentService
from app.modules.promotion.service import PromotionService
from app.modules.shipping.service import ShippingService
from app.modules.notifications.service import NotificationService
from . import bp
from .service import OrderService

svc = OrderService()


def _render_checkout(customer_id, voucher_code="", vnpay_enabled=False,
                     form_data=None):
    items = CartService().get_items(customer_id)
    cart_subtotal = sum(float(item["price"]) * item["qty"] for item in items)
    return render_template(
        "order/checkout.html",
        voucher_code=voucher_code,
        form_data=form_data or {},
        vouchers=PromotionService().list_available_vouchers(customer_id),
        cart_subtotal=cart_subtotal,
        vnpay_enabled=vnpay_enabled,
    )


@bp.route("/checkout", methods=["GET", "POST"])
@require_role("customer")
def checkout():
    if request.method == "POST":
        payment_method = request.form.get("payment_method", "cod")
        payments = PaymentService()
        if payment_method == "vnpay" and not payments.vnpay_configured():
            flash(
                "VNPay chưa được cấu hình. Kiểm tra TMN Code và Hash Secret.",
                "danger",
            )
            return _render_checkout(
                session["user_id"],
                (request.form.get("voucher") or "").strip().upper(),
                vnpay_enabled=False,
                form_data=request.form,
            )
        try:
            oid = svc.place_order(
                session["user_id"],
                request.form.get("address", ""),
                request.form.get("phone", ""),
                request.form.get("voucher") or None,
                payment_method,
            )
            try:
                NotificationService().notify_order_created(
                    oid,
                    session["user_id"],
                )
            except MySQLConnectorError:
                current_app.logger.exception(
                    "Failed to store order-created notification for order %s",
                    oid,
                )
                flash(
                    f"Đơn hàng #{oid} đã được tạo, nhưng thông báo chưa lưu được.",
                    "warning",
                )
            if payment_method == "vnpay":
                return redirect(url_for("payment.start_vnpay", order_id=oid))
            flash(f"Đặt hàng thành công! Mã đơn #{oid}", "success")
            return redirect(url_for("order.history"))
        except AppException as exc:
            flash(exc.message, "danger")
    return _render_checkout(
        session["user_id"],
        (request.form.get("voucher") or request.args.get("voucher") or "").strip().upper(),
        vnpay_enabled=PaymentService().vnpay_configured(),
        form_data=request.form if request.method == "POST" else None,
    )


@bp.route("/history")
@require_role("customer")
def history():
    orders = svc.history(session["user_id"])
    return render_template("order/history.html", orders=orders)


@bp.route("/print/<int:order_id>")
@require_role("customer")
def print_order(order_id):
    order = svc.get(order_id)
    if not order or order["customer_id"] != session["user_id"]:
        from flask import abort
        abort(404)
    return render_template("pages/print/order_invoice.html", order=order)


@bp.route("/manage")
@require_role("sales", "manager")
def manage():
    return render_template(
        "order/manage.html",
        orders=svc.list_for_staff(),
        user_role=session.get("role"),
        carriers=ShippingService.CARRIERS,
    )


@bp.route("/manage/<int:order_id>/status", methods=["POST"])
@require_role("sales")
@require_permission("order.confirm", "order.cancel")
def update_managed_status(order_id):
    flash("Đơn hàng được xử lý tự động bởi hệ thống.", "info")
    return redirect(url_for("order.manage"))