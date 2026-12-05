from app.core.base_repository import BaseRepository


class AuthRepository(BaseRepository):
    def find_by_username(self, username):
        # Join với bảng departments để lấy department_code
        return self.fetch_one("""
            SELECT u.*, d.code AS department_code
            FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            WHERE u.username = %s
        """, (username,))

    def find_by_email(self, email):
        return self.fetch_one("SELECT * FROM users WHERE email = %s", (email,))

    def find_by_id(self, user_id):
        return self.fetch_one("""
            SELECT u.*, d.code AS department_code
            FROM users u
            LEFT JOIN departments d ON d.id = u.department_id
            WHERE u.id = %s
        """, (user_id,))

    def create_user(self, username, password_hash, full_name, email=None, department_id=None):
        # ĐÃ SỬA: Bỏ cột role và department (text), dùng department_id (FK)
        return self.execute("""
            INSERT INTO users (username, password_hash, full_name, email, department_id, status)
            VALUES (%s, %s, %s, %s, %s, 'active')
        """, (username, password_hash, full_name, email, department_id))

    def create_customer_profile(self, user_id):
        return self.execute("""
            INSERT INTO customers (user_id, tier, points, total_spent)
            VALUES (%s, 'bronze', 0, 0)
        """, (user_id,))

    def log_attempt(self, username, ip, success, user_agent=None):
        self.execute("""
            INSERT INTO login_attempts (username, ip, success, user_agent)
            VALUES (%s, %s, %s, %s)
        """, (username, ip, 1 if success else 0, user_agent))

    def count_recent_failures(self, username, ip, minutes=15):
        row = self.fetch_one("""
            SELECT COUNT(*) AS c FROM login_attempts
            WHERE (username = %s OR ip = %s) AND success = 0
              AND created_at >= DATE_SUB(NOW(), INTERVAL %s MINUTE)
        """, (username, ip, minutes))
        return int(row["c"] or 0)

    # ============================================================
    # RBAC
    # ============================================================
    def get_user_permissions(self, user_id):
        return self.fetch_all("""
            SELECT DISTINCT p.code
            FROM user_roles ur
            JOIN role_permissions rp ON ur.role_id = rp.role_id
            JOIN permissions p ON rp.permission_id = p.id
            WHERE ur.user_id = %s
        """, (user_id,))

    def get_user_roles(self, user_id):
        return self.fetch_all("""
            SELECT r.code FROM user_roles ur
            JOIN roles r ON ur.role_id = r.id
            WHERE ur.user_id = %s
        """, (user_id,))

    def get_primary_role(self, user_id):
        # ĐÃ THÊM: Hàm này giải quyết lỗi KeyError: 'role'
        """Lấy 1 role chính (dùng cho session.role)."""
        row = self.fetch_one("""
            SELECT r.code FROM user_roles ur
            JOIN roles r ON ur.role_id = r.id
            WHERE ur.user_id = %s
            ORDER BY r.id ASC LIMIT 1
        """, (user_id,))
        return row["code"] if row else "customer"

    def assign_role(self, user_id, role_code, assigned_by=None):
        self.execute("""
            INSERT IGNORE INTO user_roles (user_id, role_id, assigned_by)
            SELECT %s, id, %s FROM roles WHERE code = %s
        """, (user_id, assigned_by, role_code))

    def revoke_role(self, user_id, role_code):
        self.execute("""
            DELETE ur FROM user_roles ur
            JOIN roles r ON ur.role_id = r.id
            WHERE ur.user_id = %s AND r.code = %s
        """, (user_id, role_code))