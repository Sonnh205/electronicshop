import re
from app.core.exceptions import ValidationError
from app.core.security import hash_password, verify_password, needs_rehash
from .repository import AuthRepository


class AuthService:
    def __init__(self):
        self.repo = AuthRepository()

    def authenticate(self, username, password, ip=None, user_agent=None):
        ip = ip or "0.0.0.0"

        # Chống brute-force
        if self.repo.count_recent_failures(username, ip, minutes=15) >= 10:
            self.repo.log_attempt(username, ip, False, user_agent)
            raise ValidationError(
                "Quá nhiều lần đăng nhập sai. Vui lòng thử lại sau 15 phút.")

        user = self.repo.find_by_username(username)
        if not user or user["status"] != "active":
            self.repo.log_attempt(username, ip, False, user_agent)
            return None

        if not verify_password(password, user["password_hash"]):
            self.repo.log_attempt(username, ip, False, user_agent)
            return None

        if needs_rehash(user["password_hash"]):
            self.repo.execute(
                "UPDATE users SET password_hash=%s WHERE id=%s",
                (hash_password(password), user["id"]))

        self.repo.log_attempt(username, ip, True, user_agent)
        self.repo.execute(
            "UPDATE users SET last_login=NOW() WHERE id=%s", (user["id"],))

        # ⬇️ BỔ SUNG: Lấy role chính và department từ DB để gắn vào session
        user["role"] = self.repo.get_primary_role(user["id"])
        user["department"] = user.get("department_code")

        return user

    def register(self, username, password, confirm_password, full_name, email):
        # ... (Giữ nguyên phần register như cũ) ...
        username = (username or "").strip()
        email = (email or "").strip().lower()
        full_name = (full_name or "").strip()

        if not username or len(username) < 4:
            raise ValidationError("Tên đăng nhập phải có ít nhất 4 ký tự")
        if not re.match(r"^[a-zA-Z0-9_]+$", username):
            raise ValidationError("Tên đăng nhập chỉ chứa chữ, số, gạch dưới")
        if not password or len(password) < 8:
            raise ValidationError("Mật khẩu phải có ít nhất 8 ký tự")
        if password != confirm_password:
            raise ValidationError("Mật khẩu xác nhận không khớp")
        if email and not re.match(r"^\S+@\S+\.\S+$", email):
            raise ValidationError("Email không đúng định dạng")
        if not full_name:
            raise ValidationError("Họ tên không được để trống")

        if self.repo.find_by_username(username):
            raise ValidationError("Tên đăng nhập đã tồn tại")
        if email and self.repo.find_by_email(email):
            raise ValidationError("Email đã được sử dụng")

        user_id = self.repo.create_user(
            username=username,
            password_hash=hash_password(password),
            full_name=full_name,
            email=email or None,
        )
        self.repo.create_customer_profile(user_id)
        self.repo.assign_role(user_id, "customer")
        return user_id