from flask import render_template, request, jsonify, redirect, url_for, flash, session
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException
from . import bp
from .service import WarrantyService

svc = WarrantyService()


@bp.route("/lookup", methods=["GET", "POST"])
def lookup():
    result = None
    if request.method == "POST":
        result = svc.lookup_serial(request.form.get("serial", ""))
    return render_template("warranty/lookup.html", result=result)


@bp.route("/api/lookup")
def api_lookup():
    serial = request.args.get("serial", "")
    result = svc.lookup_serial(serial)
    return (jsonify(result) if result else (jsonify({}), 404))


@bp.route("/request", methods=["GET", "POST"])
@require_role("customer")
def request_warranty():
    if request.method == "POST":
        try:
            svc.create_ticket(
                session["user_id"],
                int(request.form.get("order_item_id", "")),
                request.form.get("serial", ""),
                request.form.get("type", ""),
                request.form.get("diagnosis", ""),
            )
        except (AppException, ValueError) as exc:
            message = exc.message if isinstance(exc, AppException) else "Sản phẩm không hợp lệ"
            flash(message, "danger")
        else:
            flash("Đã gửi yêu cầu bảo hành.", "success")
        return redirect(url_for("warranty.request_warranty"))

    return render_template(
        "warranty/request.html",
        items=svc.customer_order_items(session["user_id"]),
        tickets=svc.customer_tickets(session["user_id"]),
    )


@bp.route("/manage")
@require_role("cskh", "manager")
@require_permission("warranty.process", "report.view")
def manage():
    return render_template("warranty/manage.html", tickets=svc.staff_queue())


@bp.route("/manage/<int:ticket_id>", methods=["POST"])
@require_role("cskh")
@require_permission("warranty.process")
def update_ticket(ticket_id):
    try:
        svc.update_ticket(
            ticket_id,
            request.form.get("status", ""),
            request.form.get("diagnosis", ""),
            request.form.get("resolution", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã cập nhật phiếu bảo hành.", "success")
    return redirect(url_for("warranty.manage"))