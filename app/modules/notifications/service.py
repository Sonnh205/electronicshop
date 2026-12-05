from app.core.base_repository import BaseRepository


class NotificationService:
    def __init__(self):
        self.repo = BaseRepository()

    @staticmethod
    def insert_for_user(cur, recipient_id, category, title, message, target_url):
        cur.execute("""
            INSERT INTO notifications(
                recipient_id, category, title, message, target_url
            )
            VALUES (%s,%s,%s,%s,%s)
        """, (recipient_id, category, title, message, target_url))

    def list_for_user(self, recipient_id, limit=50):
        return self.repo.fetch_all("""
            SELECT id, category, title, message, target_url, created_at, read_at
            FROM notifications
            WHERE recipient_id=%s
            ORDER BY created_at DESC, id DESC
            LIMIT %s
        """, (recipient_id, limit))

    def recent_for_user(self, recipient_id, limit=8):
        return self.repo.fetch_all("""
            SELECT id, category, title, message, target_url, created_at, read_at
            FROM notifications
            WHERE recipient_id=%s
            ORDER BY read_at IS NULL DESC, created_at DESC, id DESC
            LIMIT %s
        """, (recipient_id, limit))

    def unread_count(self, recipient_id):
        row = self.repo.fetch_one("""
            SELECT COUNT(*) AS count
            FROM notifications
            WHERE recipient_id=%s AND read_at IS NULL
        """, (recipient_id,))
        return row["count"]

    def mark_read(self, notification_id, recipient_id):
        notification = self.repo.fetch_one("""
            SELECT id FROM notifications
            WHERE id=%s AND recipient_id=%s
        """, (notification_id, recipient_id))
        if not notification:
            return False
        self.repo.execute("""
            UPDATE notifications
            SET read_at=COALESCE(read_at, NOW())
            WHERE id=%s AND recipient_id=%s
        """, (notification_id, recipient_id))
        return True

    def mark_all_read(self, recipient_id):
        self.repo.execute("""
            UPDATE notifications
            SET read_at=NOW()
            WHERE recipient_id=%s AND read_at IS NULL
        """, (recipient_id,))

    def notify_order_created(self, order_id, customer_id):
        with self.repo.cursor() as cur:
            cur.execute("""
                INSERT INTO notifications(
                    recipient_id, category, title, message, target_url
                )
                SELECT customer_id, 'order', 'Đặt hàng thành công',
                       CONCAT('Đơn hàng #', id, ' đã được tạo. Theo dõi trạng thái đơn tại đây.'),
                       '/order/history'
                FROM orders
                WHERE id=%s AND customer_id=%s
            """, (order_id, customer_id))
            if cur.rowcount != 1:
                raise RuntimeError(
                    f"Could not notify customer {customer_id} about order {order_id}"
                )

    @staticmethod
    def insert_promotion_notifications(cur, promotion_id):
        cur.execute("""
            INSERT INTO notifications(
                recipient_id, category, title, message, target_url
            )
            SELECT c.user_id, 'promotion', 'Khuyến mãi mới',
                   CONCAT('Chương trình \"', p.name,
                          '\" bắt đầu từ ',
                          DATE_FORMAT(p.start_at, '%d/%m/%Y %H:%i'),
                          '. Xem các sản phẩm đang áp dụng.'),
                   '/catalog/'
            FROM promotions p
            CROSS JOIN customers c
            JOIN users u ON u.id=c.user_id AND u.status='active'
            WHERE p.id=%s AND p.end_at>NOW()
        """, (promotion_id,))
        return cur.rowcount

    @staticmethod
    def insert_voucher_notifications(cur, voucher_id):
        cur.execute("""
            INSERT INTO notifications(
                recipient_id, category, title, message, target_url
            )
            SELECT c.user_id, 'voucher', 'Mã ưu đãi mới',
                   CONCAT('Mã ', v.code, ' có thể áp dụng từ ',
                          DATE_FORMAT(v.start_at, '%d/%m/%Y %H:%i'), '.'),
                   '/promotion/vouchers'
            FROM vouchers v
            CROSS JOIN customers c
            JOIN users u ON u.id=c.user_id AND u.status='active'
            WHERE v.id=%s AND v.end_at>NOW()
        """, (voucher_id,))
        return cur.rowcount

    def notify_customers_about_promotion(self, promotion_id):
        with self.repo.cursor() as cur:
            return self.insert_promotion_notifications(cur, promotion_id)

    def notify_customers_about_voucher(self, voucher_id):
        with self.repo.cursor() as cur:
            return self.insert_voucher_notifications(cur, voucher_id)
