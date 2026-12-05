from flask import render_template, request, redirect, url_for, flash, session
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException
from app.modules.auth.repository import AuthRepository
from . import bp
from .service import InventoryService

svc = InventoryService()


@bp.route("/")
@require_role("sales")
@require_permission(
    "stock.import", "stock.export", "stock.adjust", "stock.count",
)
def list_view():
    permissions = {
        row["code"]
        for row in AuthRepository().get_user_permissions(session["user_id"])
    }
    return render_template(
        "inventory/list.html",
        stock=svc.list_stock(),
        movements=svc.list_movements(),
        variants=svc.list_variants(),
        warehouses=svc.list_warehouses(),
        permissions=permissions,
    )


@bp.route("/import", methods=["POST"])
@require_role("sales")
@require_permission("stock.import")
def import_stock():
    try:
        svc.import_stock(
            int(request.form["warehouse_id"]),
            int(request.form["variant_id"]),
            int(request.form["qty"]),
            request.form.get("reason", ""))
    except (AppException, ValueError) as exc:
        message = exc.message if isinstance(exc, AppException) else "Dữ liệu nhập kho không hợp lệ"
        flash(message, "danger")
    else:
        flash("Nhập kho thành công", "success")
    return redirect(url_for("inventory.list_view"))


@bp.route("/export", methods=["POST"])
@require_role("sales")
@require_permission("stock.export")
def export_stock():
    try:
        svc.export_stock(
            int(request.form["warehouse_id"]),
            int(request.form["variant_id"]),
            int(request.form["qty"]),
            request.form.get("reason", ""),
        )
    except (AppException, ValueError) as exc:
        message = exc.message if isinstance(exc, AppException) else "Dữ liệu xuất kho không hợp lệ"
        flash(message, "danger")
    else:
        flash("Xuất kho thành công", "success")
    return redirect(url_for("inventory.list_view"))


@bp.route("/count", methods=["POST"])
@require_role("sales")
@require_permission("stock.count")
def count_stock():
    try:
        warehouse_id = int(request.form.get("warehouse_id", ""))
        variant_id = int(request.form.get("variant_id", ""))
        counted_qty = int(request.form.get("counted_qty", ""))
        reason = request.form.get("reason", "")
        svc.count_stock(warehouse_id, variant_id, counted_qty, reason)
        flash("Đã ghi nhận kết quả kiểm kê.", "success")
    except (AppException, ValueError) as exc:
        message = exc.message if isinstance(exc, AppException) else "Dữ liệu kiểm kê không hợp lệ"
        flash(message, "danger")
    return redirect(url_for("inventory.list_view"))


@bp.route("/adjust", methods=["POST"])
@require_role("sales")
@require_permission("stock.adjust.propose")
def adjust_stock():
    try:
        svc.adjust_stock(
            int(request.form.get("warehouse_id", "")),
            int(request.form.get("variant_id", "")),
            int(request.form.get("delta", "")),
            request.form.get("reason", ""),
        )
    except (AppException, ValueError) as exc:
        message = exc.message if isinstance(exc, AppException) else "Dữ liệu điều chỉnh kho không hợp lệ"
        flash(message, "danger")
    else:
        flash("Đã cập nhật tồn kho.", "success")
    return redirect(url_for("inventory.list_view"))