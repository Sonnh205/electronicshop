from flask import request, redirect, url_for, flash, session, jsonify, render_template
from app.core.decorators import require_role
from app.core.exceptions import AppException, NotFound, ValidationError
from . import bp
from .service import PaymentService

svc = PaymentService()


@bp.route("/create/<int:order_id>", methods=["POST"])
@require_role("customer")
def create(order_id):
    try:
        method = request.form.get("method", "cod")
        svc.create_for_customer(order_id, session["user_id"], method)
        if method == "vnpay":
            return redirect(url_for("payment.start_vnpay", order_id=order_id))
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã ghi nhận phương thức thanh toán cho đơn hàng.", "info")
    return redirect(url_for("order.history"))


@bp.route("/vnpay/start/<int:order_id>")
@require_role("customer")
def start_vnpay(order_id):
    try:
        payment_url = svc.create_vnpay_url(
            order_id,
            session["user_id"],
            request.remote_addr,
        )
    except AppException as exc:
        flash(exc.message, "danger")
        return redirect(url_for("order.history"))
    return redirect(payment_url)


@bp.route("/vnpay/return", methods=["GET"])
def vnpay_return():
    try:
        result = svc.process_vnpay_callback(request.args.to_dict(flat=True))
    except AppException as exc:
        return render_template(
            "payment/result.html",
            success=False,
            order_id=None,
            message=exc.message,
        ), exc.code

    return render_template(
        "payment/result.html",
        success=result["success"],
        order_id=result["order_id"],
        message=(
            "Thanh toán thành công."
            if result["success"]
            else "Giao dịch chưa hoàn tất hoặc đã bị hủy."
        ),
    )


@bp.route("/vnpay/ipn", methods=["GET"])
def vnpay_ipn():
    params = request.args.to_dict(flat=True)
    if not svc.verify_vnpay_signature(params):
        return jsonify({"RspCode": "97", "Message": "Invalid signature"})
    try:
        svc.process_vnpay_callback(params)
    except NotFound:
        return jsonify({"RspCode": "01", "Message": "Order not found"})
    except ValidationError as exc:
        if "Số tiền" in exc.message:
            return jsonify({"RspCode": "04", "Message": "Invalid amount"})
        return jsonify({"RspCode": "99", "Message": "Transaction processing error"})
    except AppException:
        return jsonify({"RspCode": "99", "Message": "Transaction processing error"})
    return jsonify({"RspCode": "00", "Message": "Confirm Success"})