"""
Module Manager — Routes cho vai trò Quản lý cửa hàng.

Bảo mật:
    - Dùng @require_role("manager") để giới hạn vai trò.
    - Các action nhạy cảm dùng @require_permission(...) để kiểm tra quyền chi tiết.
    - Trả JSON khi request là AJAX (X-Requested-With) để frontend xử lý mượt.
"""
from flask import (
    render_template, request, redirect, url_for,
    session, flash, jsonify,
)
from app.core.decorators import require_role, require_permission

from . import bp
from .dashboard_service import DashboardService
from .alert_service import AlertService
from .task_service import TaskService


# ============================================================
# KHỞI TẠO SERVICE (singleton per worker)
# ============================================================
dashboard_svc = DashboardService()
alert_svc = AlertService()
task_svc = TaskService()


# ============================================================
# HELPER
# ============================================================
def _is_ajax() -> bool:
    """Phát hiện request AJAX từ fetch / jQuery."""
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or (request.is_json and request.accept_mimetypes.best == "application/json")
    )


def _json_error(message: str, status: int = 400):
    return jsonify({"ok": False, "message": message}), status


def _json_ok(**extra):
    return jsonify({"ok": True, **extra})


# ============================================================
# FR-MGR-01 — DASHBOARD TỔNG QUAN
# ============================================================
@bp.route("/dashboard")
@require_role("manager")
def dashboard():
    """
    Hiển thị KPI hôm nay:
        - Doanh thu, lợi nhuận gộp, số đơn
        - Top sản phẩm tồn thấp
        - Top 5 bán chạy (7 ngày)
    """
    data = dashboard_svc.get_overview()
    return render_template("manager/dashboard.html", **data)


# ============================================================
# FR-MGR-02 — THEO DÕI HOẠT ĐỘNG BỘ PHẬN
# ============================================================
@bp.route("/departments")
@require_role("manager")
def departments():
    """
    Hiển thị số việc đang chờ của hai nhóm vận hành và dịch vụ khách hàng.
    """
    activity = dashboard_svc.departments_activity()
    return render_template("manager/departments.html", activity=activity)


# ============================================================
# FR-MGR-11 — CẢNH BÁO NGHIỆP VỤ BẤT THƯỜNG
# ============================================================
@bp.route("/alerts")
@require_role("manager")
def alerts():
    """
    Hiển thị danh sách cảnh báo chưa xử lý (is_ack=0).
    """
    items = alert_svc.list_active()
    return render_template("manager/alerts.html", items=items)


@bp.route("/alerts/<int:alert_id>/ack", methods=["POST"])
@require_role("manager")
def ack_alert(alert_id):
    """
    Đánh dấu cảnh báo đã xử lý (is_ack=1).
    """
    try:
        alert_svc.ack(alert_id)
        if _is_ajax():
            return _json_ok()
        flash("Đã đánh dấu xử lý cảnh báo", "success")
    except Exception as e:
        if _is_ajax():
            return _json_error(str(e))
        flash(str(e), "danger")
    return redirect(url_for("manager.alerts"))


@bp.route("/alerts/scan", methods=["POST"])
@require_role("manager")
def scan_alerts():
    """
    Quét lại các bất thường: tồn kho thấp, tỷ lệ hủy đơn cao, ...
    Có thể chạy thủ công từ UI.
    """
    try:
        alert_svc.scan_anomalies()
        if _is_ajax():
            return _json_ok()
        flash("Đã quét xong các bất thường", "info")
    except Exception as e:
        if _is_ajax():
            return _json_error(str(e))
        flash(str(e), "danger")
    return redirect(url_for("manager.alerts"))


# ============================================================
# FR-MGR-12 — ĐIỀU PHỐI CÔNG VIỆC (KANBAN)
# ============================================================
@bp.route("/tasks")
@require_role("manager", "sales", "cskh")
def tasks_kanban():
    """
    Bảng công việc Kanban theo 4 cột: todo / in_progress / done / blocked.
    Kèm danh sách users để giao việc.
    """
    role = session.get("role")
    is_manager = role == "manager"
    return render_template(
        "manager/tasks_kanban.html",
        board=task_svc.board(
            None if is_manager else session["user_id"]
        ),
        users=task_svc.list_users() if is_manager else [],
        departments=task_svc.list_departments() if is_manager else [],
        is_manager=is_manager,
    )


@bp.route("/tasks", methods=["POST"])
@require_role("manager")
def create_task():
    """
    Tạo task mới. Form POST:
        title, assignee_id, department, due_date
    """
    try:
        task_svc.create(
            title=(request.form.get("title") or "").strip(),
            assignee_id=int(request.form.get("assignee_id") or 0),
            department_id=int(request.form["department_id"])
            if request.form.get("department_id")
            else None,
            due_date=request.form.get("due_date") or None,
            created_by=session["user_id"],
        )
        flash("Đã giao việc", "success")
    except Exception as e:
        flash(str(e), "danger")

@bp.route("/tasks/<int:task_id>/status", methods=["POST"])
@require_role("sales", "cskh")
def update_task_status(task_id):
    status = request.form.get("status", "")
    try:
        task_svc.update_status(task_id, status, session["user_id"])
    except Exception as exc:
        if _is_ajax():
            return _json_error(str(exc), 422)
        flash(str(exc), "danger")
    else:
        if _is_ajax():
            return _json_ok(status=status)
        flash("Đã cập nhật trạng thái công việc.", "success")
    return redirect(url_for("manager.tasks_kanban"))
