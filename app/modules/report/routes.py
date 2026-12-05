from flask import render_template, request, url_for
from app.core.decorators import require_role
from . import bp
from .service import ReportService

svc = ReportService()


@bp.route("/revenue")
@require_role("manager", "cskh")
def revenue():
    period, year, month, start, end = svc.period_bounds(
        request.args.get("period", "month"),
        request.args.get("year"),
        request.args.get("month"),
    )
    rows = svc.revenue_between(start, end, period)
    top = svc.top_products_between(start, end)

    if period == "month":
        if month == 1:
            previous_year, previous_month = year - 1, 12
        else:
            previous_year, previous_month = year, month - 1
        previous_url = url_for(
            "report.revenue",
            period="month",
            year=previous_year,
            month=previous_month,
        )
        title = f"Tháng {month:02d}/{year}"
    else:
        previous_url = None
        title = f"Năm {year}"

    return render_template(
        "report/revenue.html",
        rows=rows,
        top=top,
        period=period,
        year=year,
        month=month,
        title=title,
        previous_url=previous_url,
    )