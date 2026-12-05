import re
import json

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError
from app.core.security import hash_password
from mysql.connector.errors import IntegrityError


class AdminService:
    def __init__(self):
        self.repo = BaseRepository()

    @staticmethod
    def _audit(cur, actor_id, action, entity, entity_id, detail):
        cur.execute("""
            INSERT INTO audit_logs(user_id, action, entity, entity_id, detail)
            VALUES (%s,%s,%s,%s,%s)
        """, (
            actor_id, action, entity, entity_id,
            json.dumps(detail, ensure_ascii=False),
        ))

    def list_users(self):
        return self.repo.fetch_all("""
            SELECT u.id, u.username, u.full_name, u.email, u.phone,
                   COALESCE(
                       GROUP_CONCAT(DISTINCT r.code ORDER BY r.code SEPARATOR ', '),
                       'Chưa gán vai trò'
                   ) AS role,
                   d.code AS department, u.status,
                   GROUP_CONCAT(DISTINCT r.code ORDER BY r.code SEPARATOR ', ') AS roles,
                   merged_target.username AS merged_into
            FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            LEFT JOIN user_roles ur ON ur.user_id = u.id
            LEFT JOIN roles r ON ur.role_id = r.id
            LEFT JOIN account_merges am ON am.source_user_id = u.id
            LEFT JOIN users merged_target ON merged_target.id = am.target_user_id
            GROUP BY u.id, d.code, merged_target.username
            ORDER BY u.id
        """)

    def list_roles(self):
        return self.repo.fetch_all(
            "SELECT code, name, department_id, is_system FROM roles ORDER BY id")

    def get_user(self, user_id):
        user = self.repo.fetch_one("""
            SELECT u.id, u.username, u.full_name, u.email, u.phone, u.status,
                   GROUP_CONCAT(DISTINCT r.code ORDER BY r.code SEPARATOR ', ') AS roles,
                   merged_target.username AS merged_into
            FROM users u
            LEFT JOIN user_roles ur ON ur.user_id=u.id
            LEFT JOIN roles r ON r.id=ur.role_id
            LEFT JOIN account_merges am ON am.source_user_id=u.id
            LEFT JOIN users merged_target ON merged_target.id=am.target_user_id
            WHERE u.id=%s
            GROUP BY u.id, merged_target.username
        """, (user_id,))
        if not user:
            raise NotFound("Tài khoản không tồn tại")
        return user

    @staticmethod
    def _validate_account(username, full_name, email, phone, password=None):
        username = (username or "").strip()
        full_name = (full_name or "").strip()
        email = (email or "").strip().lower() or None
        phone = (phone or "").strip() or None

        if not re.fullmatch(r"[a-zA-Z0-9_]{4,50}", username):
            raise ValidationError(
                "Tên đăng nhập phải có 4–50 ký tự gồm chữ, số hoặc dấu gạch dưới"
            )
        if not full_name or len(full_name) > 100:
            raise ValidationError("Họ tên phải từ 1 đến 100 ký tự")
        if email and (
            len(email) > 100 or not re.fullmatch(r"\S+@\S+\.\S+", email)
        ):
            raise ValidationError("Email không hợp lệ")
        if phone and len(phone) > 20:
            raise ValidationError("Số điện thoại không được vượt quá 20 ký tự")
        if password is not None and len(password) < 8:
            raise ValidationError("Mật khẩu phải có ít nhất 8 ký tự")
        return username, full_name, email, phone

    def create_user(self, username, password, full_name, email, phone, role_code,
                    assigned_by):
        username, full_name, email, phone = self._validate_account(
            username, full_name, email, phone, password)
        if role_code not in {role["code"] for role in self.list_roles()}:
            raise ValidationError("Vai trò không hợp lệ")
        password_hash = hash_password(password)

        try:
            with self.repo.cursor() as cur:
                cur.execute("""
                    INSERT INTO users(
                        username, password_hash, full_name, email, phone,
                        department_id, status
                    )
                    SELECT %s, %s, %s, %s, %s, department_id, 'active'
                    FROM roles WHERE code=%s
                """, (
                    username, password_hash, full_name, email, phone, role_code,
                ))
                if cur.rowcount != 1:
                    raise ValidationError("Không tìm thấy vai trò được chọn")
                user_id = cur.lastrowid
                cur.execute("""
                    INSERT INTO user_roles(user_id, role_id, assigned_by)
                    SELECT %s, id, %s FROM roles WHERE code=%s
                """, (user_id, assigned_by, role_code))
                if role_code == "customer":
                    cur.execute(
                        "INSERT INTO customers(user_id) VALUES (%s)", (user_id,))
                self._audit(cur, assigned_by, "create", "user", user_id, {
                    "username": username, "role": role_code,
                })
                return user_id
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError(
                    "Tên đăng nhập hoặc email đã được sử dụng"
                ) from exc
            raise

    def update_user(self, user_id, full_name, email, phone, status, actor_id,
                    password=None):
        user = self.get_user(user_id)
        if user["merged_into"]:
            raise ValidationError(
                f"Tài khoản đã được gộp vào '{user['merged_into']}' và không thể sửa."
            )
        _, full_name, email, phone = self._validate_account(
            user["username"], full_name, email, phone, password)
        if status not in {"active", "inactive", "banned"}:
            raise ValidationError("Trạng thái tài khoản không hợp lệ")
        password_hash = hash_password(password) if password else None
        try:
            with self.repo.cursor() as cur:
                if status != "active":
                    if user_id == actor_id:
                        raise ValidationError(
                            "Bạn không thể khóa tài khoản đang đăng nhập"
                        )
                    self._ensure_admin_remains(cur, user_id)
                cur.execute("""
                    UPDATE users
                    SET full_name=%s, email=%s, phone=%s, status=%s,
                        password_hash=COALESCE(%s, password_hash)
                    WHERE id=%s
                """, (
                    full_name, email, phone, status, password_hash, user_id,
                ))
                self._audit(cur, actor_id, "update", "user", user_id, {
                    "status": status,
                })
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError(
                    "Email đã được sử dụng bởi tài khoản khác"
                ) from exc
            raise

    def deactivate_user(self, user_id, actor_id):
        if user_id == actor_id:
            raise ValidationError("Bạn không thể vô hiệu hóa tài khoản đang đăng nhập")
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT id, status FROM users WHERE id=%s FOR UPDATE
            """, (user_id,))
            user = cur.fetchone()
            if not user:
                raise NotFound("Tài khoản không tồn tại")
            if user["status"] != "active":
                raise ValidationError("Tài khoản này đã bị vô hiệu hóa")

            self._ensure_admin_remains(cur, user_id)
            cur.execute(
                "UPDATE users SET status='inactive' WHERE id=%s", (user_id,))
            self._audit(cur, actor_id, "deactivate", "user", user_id, {})

    @staticmethod
    def _ensure_admin_remains(cur, user_id):
        cur.execute("""
            SELECT r.code
            FROM users u
            JOIN user_roles ur ON ur.user_id=u.id
            JOIN roles r ON r.id=ur.role_id
            WHERE u.id=%s AND r.code='admin'
        """, (user_id,))
        if not cur.fetchone():
            return
        cur.execute("""
            SELECT u.id
            FROM users u
            JOIN user_roles ur ON ur.user_id=u.id
            JOIN roles r ON r.id=ur.role_id
            WHERE u.status='active' AND r.code='admin'
            FOR UPDATE
        """)
        if len(cur.fetchall()) <= 1:
            raise ValidationError("Không thể vô hiệu hóa admin cuối cùng")
