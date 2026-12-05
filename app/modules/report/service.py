from datetime import date

from app.core.base_repository import BaseRepository


class ReportService:
    def __init__(self):
        self.repo = BaseRepository()

    def revenue(self, days=30):
        return self.repo.fetch_all("""
            SELECT DATE(created_at) AS day,
                   SUM(total_amount) AS revenue,
                   SUM(total_amount - cost_amount) AS gross_profit,
                   COUNT(*) AS order_count
            FROM orders
            WHERE status != 'cancelled'
              AND created_at >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
            GROUP BY DATE(created_at) ORDER BY day
        """, (days,))

    def top_products(self, days=30):
        return self.repo.fetch_all("""
            SELECT oi.sku, oi.product_name, SUM(oi.qty) AS sold
            FROM order_items oi
            JOIN orders o ON oi.order_id=o.id
            WHERE o.created_at >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
            GROUP BY oi.sku, oi.product_name
            ORDER BY sold DESC LIMIT 10
        """, (days,))

    @staticmethod
    def period_bounds(period, year, month):
        today = date.today()
        try:
            year = int(year)
        except (TypeError, ValueError):
            year = today.year
        if not 1 <= year <= 9998:
            year = today.year

        if period == "year":
            start = date(year, 1, 1)
            end = date(year + 1, 1, 1)
            return period, year, None, start, end

        try:
            month = int(month)
        except (TypeError, ValueError):
            month = today.month
        if not 1 <= month <= 12:
            month = today.month

        start = date(year, month, 1)
        if month == 12:
            end = date(year + 1, 1, 1)
        else:
            end = date(year, month + 1, 1)
        return "month", year, month, start, end

    def revenue_between(self, start, end, period):
        if period == "year":
            period_expression = "DATE_FORMAT(created_at, '%Y-%m')"
        else:
            period_expression = "DATE(created_at)"
        return self.repo.fetch_all(f"""
            SELECT {period_expression} AS period,
                   SUM(total_amount) AS revenue,
                   SUM(total_amount - cost_amount) AS gross_profit,
                   COUNT(*) AS order_count
            FROM orders
            WHERE status != 'cancelled'
              AND created_at >= %s AND created_at < %s
            GROUP BY period
            ORDER BY period
        """, (start, end))

    def top_products_between(self, start, end):
        return self.repo.fetch_all("""
            SELECT oi.sku, oi.product_name, SUM(oi.qty) AS sold
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            WHERE o.status != 'cancelled'
              AND o.created_at >= %s AND o.created_at < %s
            GROUP BY oi.sku, oi.product_name
            ORDER BY sold DESC
            LIMIT 10
        """, (start, end))