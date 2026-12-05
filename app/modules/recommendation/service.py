from app.core.base_repository import BaseRepository


class RecommendationService:
    def __init__(self):
        self.repo = BaseRepository()

    def similar_products(self, product_id, limit=8):
        return self.repo.fetch_all("""
            SELECT p2.id, p2.name, MIN(pv.price) AS min_price
            FROM products p1
            JOIN products p2 ON p1.category_id=p2.category_id AND p2.id!=p1.id
            JOIN product_variants pv ON pv.product_id=p2.id
            WHERE p1.id=%s AND p2.status='active'
            GROUP BY p2.id LIMIT %s
        """, (product_id, limit))

    def frequently_bought_together(self, product_id, limit=5):
        return self.repo.fetch_all("""
            SELECT pv2.product_id, p2.name, COUNT(*) AS co_count
            FROM order_items oi1
            JOIN order_items oi2 ON oi1.order_id=oi2.order_id
                AND oi2.variant_id != oi1.variant_id
            JOIN product_variants pv1 ON oi1.variant_id=pv1.id
            JOIN product_variants pv2 ON oi2.variant_id=pv2.id
            JOIN products p2 ON pv2.product_id=p2.id
            WHERE pv1.product_id=%s
            GROUP BY pv2.product_id, p2.name
            ORDER BY co_count DESC LIMIT %s
        """, (product_id, limit))