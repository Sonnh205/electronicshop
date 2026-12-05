import re

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError
from mysql.connector.errors import IntegrityError


class CustomerService:
    def __init__(self):
        self.repo = BaseRepository()

    def profile(self, user_id):
        user = self.repo.fetch_one("""
            SELECT u.id, u.username, u.full_name, u.email, u.phone,
                   u.status, u.last_login, d.name AS department_name,
                   (
                       SELECT r.code
                       FROM user_roles ur
                       JOIN roles r ON r.id = ur.role_id
                       WHERE ur.user_id = u.id
                       ORDER BY r.id
                       LIMIT 1
                   ) AS role
            FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            WHERE u.id=%s
        """, (user_id,))
        if not user:
            raise NotFound("Tài khoản không tồn tại")

        customer = None
        addresses = []
        if user["role"] == "customer":
            customer = self.repo.fetch_one(
                "SELECT * FROM customers WHERE user_id=%s", (user_id,))
            addresses = self.repo.fetch_all(
                "SELECT * FROM addresses WHERE customer_id=%s", (user_id,))

        return {
            "user": user,
            "customer": customer,
            "addresses": addresses,
        }

    def update_account(self, user_id, full_name, email, phone):
        full_name = (full_name or "").strip()
        email = (email or "").strip().lower() or None
        phone = (phone or "").strip() or None

        if not full_name:
            raise ValidationError("Họ tên không được để trống")
        if len(full_name) > 100:
            raise ValidationError("Họ tên không được vượt quá 100 ký tự")
        if email and (
            len(email) > 100 or not re.fullmatch(r"\S+@\S+\.\S+", email)
        ):
            raise ValidationError("Email không hợp lệ")
        if phone and len(phone) > 20:
            raise ValidationError("Số điện thoại không được vượt quá 20 ký tự")

        existing = self.repo.fetch_one(
            "SELECT id FROM users WHERE email=%s AND id<>%s",
            (email, user_id),
        ) if email else None
        if existing:
            raise ValidationError("Email đã được sử dụng bởi tài khoản khác")

        try:
            self.repo.execute("""
                UPDATE users
                SET full_name=%s, email=%s, phone=%s
                WHERE id=%s
            """, (full_name, email, phone, user_id))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError(
                    "Email đã được sử dụng bởi tài khoản khác"
                ) from exc
            raise

    def add_address(self, user_id, province, district, ward, detail):
        return self.repo.execute("""
            INSERT INTO addresses(customer_id, province, district, ward, detail)
            VALUES (%s,%s,%s,%s,%s)
        """, (user_id, province, district, ward, detail))

    def create_support_ticket(self, user_id, subject, content, order_id=None):
        subject = (subject or "").strip()
        content = (content or "").strip()
        if not subject or len(subject) > 200:
            raise ValidationError("Tiêu đề yêu cầu phải từ 1 đến 200 ký tự")
        if not content:
            raise ValidationError("Vui lòng nhập nội dung cần hỗ trợ")
        if order_id is not None:
            order = self.repo.fetch_one(
                "SELECT id FROM orders WHERE id=%s AND customer_id=%s",
                (order_id, user_id),
            )
            if not order:
                raise ValidationError("Đơn hàng không tồn tại trong tài khoản")
        return self.repo.execute("""
            INSERT INTO support_tickets(customer_id, order_id, subject, content)
            VALUES (%s,%s,%s,%s)
        """, (user_id, order_id, subject, content))

    def support_tickets(self, user_id):
        return self.repo.fetch_all("""
            SELECT st.*, u.username AS assigned_username
            FROM support_tickets st
            LEFT JOIN users u ON u.id=st.assigned_to
            WHERE st.customer_id=%s
            ORDER BY st.created_at DESC
        """, (user_id,))

    def support_queue(self):
        return self.repo.fetch_all("""
            SELECT st.*, customer.username AS customer_username,
                   customer.full_name AS customer_name,
                   assignee.username AS assigned_username
            FROM support_tickets st
            JOIN users customer ON customer.id=st.customer_id
            LEFT JOIN users assignee ON assignee.id=st.assigned_to
            ORDER BY st.created_at DESC
            LIMIT 200
        """)

    def list_customers(self):
        return self.repo.fetch_all("""
            SELECT u.id, u.username, u.full_name, u.email, u.phone,
                   u.status, u.created_at,
                   (SELECT COUNT(*) FROM orders o
                    WHERE o.customer_id=u.id) AS order_count,
                   (SELECT COUNT(*) FROM support_tickets st
                    WHERE st.customer_id=u.id) AS support_count
            FROM customers c
            JOIN users u ON u.id=c.user_id
            ORDER BY u.created_at DESC
            LIMIT 500
        """)

    def update_support_ticket(self, ticket_id, status, assigned_to):
        if status not in {"open", "in_progress", "resolved", "closed"}:
            raise ValidationError("Trạng thái yêu cầu hỗ trợ không hợp lệ")
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT id FROM support_tickets WHERE id=%s FOR UPDATE
            """, (ticket_id,))
            if not cur.fetchone():
                raise NotFound("Yêu cầu hỗ trợ không tồn tại")
            cur.execute("""
                SELECT 1
                FROM users u
                JOIN user_roles ur ON ur.user_id=u.id
                JOIN roles r ON r.id=ur.role_id
                WHERE u.id=%s AND u.status='active'
                  AND r.code IN ('manager','cskh')
                LIMIT 1
            """, (assigned_to,))
            if not cur.fetchone():
                raise ValidationError("Chỉ nhân viên CSKH hoặc quản lý mới được nhận yêu cầu")
            cur.execute("""
                UPDATE support_tickets
                SET status=%s, assigned_to=%s
                WHERE id=%s
            """, (status, assigned_to, ticket_id))