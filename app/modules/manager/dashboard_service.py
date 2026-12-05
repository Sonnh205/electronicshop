from datetime import date, timedelta
from app.core.base_repository import BaseRepository


class DashboardService:
    def __init__(self):
        self.repo = BaseRepository()

    def get_overview(self):
        today = date.today()
        daily_rows = self.repo.fetch_all("""
            SELECT DATE(created_at) AS report_date,
                   COUNT(*) AS order_count,
                   COALESCE(SUM(total_amount),0) AS revenue,
                   COALESCE(SUM(total_amount - cost_amount),0) AS gross_profit
            FROM orders
            WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 1 DAY)
              AND created_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
              AND status != 'cancelled'
            GROUP BY DATE(created_at)
        """)
        daily_by_date = {row["report_date"]: row for row in daily_rows}
        stats = daily_by_date.get(today, {
            "order_count": 0,
            "revenue": 0,
            "gross_profit": 0,
        })
        previous_day = daily_by_date.get(today - timedelta(days=1), {
            "order_count": 0,
            "revenue": 0,
            "gross_profit": 0,
        })
        revenue_change_pct = None
        if previous_day["revenue"]:
            revenue_change_pct = round(
                (float(stats["revenue"]) / float(previous_day["revenue"]) - 1) * 100,
                1,
            )

        trend_rows = self.repo.fetch_all("""
            SELECT DATE(created_at) AS report_date,
                   COALESCE(SUM(total_amount),0) AS revenue,
                   COALESCE(SUM(total_amount - cost_amount),0) AS gross_profit
            FROM orders
            WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
              AND created_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
              AND status != 'cancelled'
            GROUP BY DATE(created_at)
            ORDER BY report_date
        """)
        trend_by_date = {row["report_date"]: row for row in trend_rows}
        trend = []
        for offset in range(6, -1, -1):
            day = today - timedelta(days=offset)
            row = trend_by_date.get(day, {})
            trend.append({
                "label": day.strftime("%d/%m"),
                "revenue": float(row.get("revenue") or 0),
                "gross_profit": float(row.get("gross_profit") or 0),
            })

        low_stock = self.repo.fetch_all(
            "SELECT vs.sku, vs.variant_name, "
            "vs.total_available AS stock_qty "
            "FROM v_variant_stock vs "
            "JOIN product_variants pv ON pv.id = vs.variant_id "
            "WHERE vs.total_available < 5 AND pv.status='active' LIMIT 10")
        low_stock_count = self.repo.fetch_one(
            "SELECT COUNT(*) AS count "
            "FROM v_variant_stock vs "
            "JOIN product_variants pv ON pv.id = vs.variant_id "
            "WHERE vs.total_available < 5 AND pv.status='active'"
        )["count"]
        top = self.repo.fetch_all("""
            SELECT oi.sku, oi.product_name, SUM(oi.qty) AS sold
            FROM order_items oi JOIN orders o ON oi.order_id=o.id
            WHERE o.created_at >= DATE_SUB(CURDATE(), INTERVAL 6 DAY)
              AND o.created_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY)
              AND o.status != 'cancelled'
            GROUP BY oi.sku, oi.product_name
            ORDER BY sold DESC LIMIT 5
        """)
        return {
            "stats": stats,
            "previous_day": previous_day,
            "revenue_change_pct": revenue_change_pct,
            "trend": trend,
            "low_stock": low_stock,
            "low_stock_count": low_stock_count,
            "top_products": top,
            "today": today,
        }

    def departments_activity(self):
        return {
            "sales": self.repo.fetch_one(
                "SELECT COUNT(*) AS c FROM orders WHERE status='pending'")["c"],
            "warehouse": self.repo.fetch_one(
                "SELECT COUNT(*) AS c FROM v_variant_stock "
                "WHERE total_available < 5")["c"],
            "warranty": self.repo.fetch_one(
                "SELECT COUNT(*) AS c FROM warranty_tickets WHERE status='received'")["c"],
            "cskh": self.repo.fetch_one(
                "SELECT COUNT(*) AS c FROM support_tickets WHERE status='open'")["c"],
            "marketing": self.repo.fetch_one(
                "SELECT COUNT(*) AS c FROM promotions "
                "WHERE start_at<=NOW() AND end_at>NOW()")["c"],
        }