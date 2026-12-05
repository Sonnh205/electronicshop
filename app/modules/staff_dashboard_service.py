from app.core.base_repository import BaseRepository


class StaffDashboardService:
    def __init__(self):
        self.repo = BaseRepository()

    def sales_overview(self):
        stats = self.repo.fetch_one("""
            SELECT
                (SELECT COUNT(*) FROM orders WHERE status='pending')
                    AS pending_orders,
                (SELECT COUNT(*) FROM v_variant_stock vs
                 JOIN product_variants pv ON pv.id=vs.variant_id
                 WHERE vs.total_available < 5 AND pv.status='active')
                    AS low_stock_count,
                (SELECT COALESCE(SUM(qty),0) FROM stock_movements
                 WHERE type='IMPORT' AND created_at >= CURDATE()
                   AND created_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY))
                    AS imported_today,
                (SELECT COALESCE(SUM(ABS(qty)),0) FROM stock_movements
                 WHERE type='EXPORT' AND created_at >= CURDATE()
                   AND created_at < DATE_ADD(CURDATE(), INTERVAL 1 DAY))
                    AS exported_today
        """)
        recent_orders = self.repo.fetch_all("""
            SELECT o.id, o.status, o.total_amount, o.created_at,
                   u.full_name AS customer_name
            FROM orders o
            JOIN users u ON u.id=o.customer_id
            ORDER BY o.created_at DESC
            LIMIT 6
        """)
        low_stock = self.repo.fetch_all("""
            SELECT vs.sku, vs.product_name, vs.variant_name,
                   vs.total_available AS stock_qty
            FROM v_variant_stock vs
            JOIN product_variants pv ON pv.id=vs.variant_id
            WHERE vs.total_available < 5 AND pv.status='active'
            ORDER BY vs.total_available, vs.product_name
            LIMIT 6
        """)
        stock_categories = self.repo.fetch_all("""
            SELECT c.name AS category, SUM(vs.total_available) AS quantity
            FROM v_variant_stock vs
            JOIN products p ON p.id=vs.product_id AND p.status='active'
            JOIN categories c ON c.id=p.category_id
            GROUP BY c.id, c.name
            ORDER BY quantity DESC
            LIMIT 6
        """)
        for category in stock_categories:
            category["quantity"] = int(category["quantity"] or 0)
        return {
            "stats": stats,
            "recent_orders": recent_orders,
            "low_stock": low_stock,
            "stock_categories": stock_categories,
        }

    def cskh_overview(self):
        stats = self.repo.fetch_one("""
            SELECT
                (SELECT COUNT(*) FROM support_tickets
                 WHERE status IN ('open','in_progress'))
                    AS open_tickets,
                (SELECT COUNT(*) FROM warranty_tickets
                 WHERE status NOT IN ('closed','rejected'))
                    AS active_warranties,
                (SELECT AVG(rating) FROM product_reviews
                 WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY))
                    AS average_rating,
                (SELECT COUNT(*) FROM product_reviews
                 WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 30 DAY))
                    AS review_count,
                (SELECT COUNT(*) FROM promotions
                 WHERE status='active' AND start_at<=NOW() AND end_at>NOW())
                    AS active_promotion_count,
                (SELECT COUNT(*) FROM customers)
                    AS customer_count
        """)
        recent_tickets = self.repo.fetch_all("""
            SELECT st.id, st.subject, st.status, st.created_at,
                   u.full_name AS customer_name
            FROM support_tickets st
            JOIN users u ON u.id=st.customer_id
            ORDER BY st.created_at DESC
            LIMIT 6
        """)
        active_promotions = self.repo.fetch_all("""
            SELECT name, end_at
            FROM promotions
            WHERE status='active' AND start_at<=NOW() AND end_at>NOW()
            ORDER BY end_at
            LIMIT 3
        """)
        return {
            "stats": stats,
            "recent_tickets": recent_tickets,
            "active_promotions": active_promotions,
        }
