from app.core.base_repository import BaseRepository


class AlertService:
    def __init__(self):
        self.repo = BaseRepository()

    def list_active(self):
        return self.repo.fetch_all(
            "SELECT * FROM alerts WHERE is_ack=0 ORDER BY created_at DESC LIMIT 100")

    def ack(self, alert_id):
        self.repo.execute("UPDATE alerts SET is_ack=1 WHERE id=%s", (alert_id,))

    def scan_anomalies(self):
        rows = self.repo.fetch_all(
            "SELECT vs.sku, vs.variant_name, "
            "vs.total_available AS stock_qty "
            "FROM v_variant_stock vs "
            "JOIN product_variants pv ON pv.id = vs.variant_id "
            "WHERE vs.total_available < 5 AND pv.status='active'")
        for r in rows:
            exists = self.repo.fetch_one("""
                SELECT id FROM alerts WHERE is_ack=0 AND alert_type='low_stock'
                AND message LIKE %s
            """, (f"%{r['sku']}%",))
            if not exists:
                self.repo.execute("""
                    INSERT INTO alerts(level, alert_type, message)
                    VALUES ('warning','low_stock',%s)
                """, (f"SKU {r['sku']} ({r['variant_name']}) còn {r['stock_qty']} đơn vị",))

        stats = self.repo.fetch_one("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) AS cancelled
            FROM orders WHERE DATE(created_at)=CURDATE()
        """)
        if stats and stats["total"] and stats["cancelled"] / stats["total"] > 0.1:
            self.repo.execute("""
                INSERT INTO alerts(level, alert_type, message)
                VALUES ('critical','high_cancel_rate',%s)
            """, (f"Tỷ lệ hủy đơn hôm nay: {stats['cancelled']}/{stats['total']}",))