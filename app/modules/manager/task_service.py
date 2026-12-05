from app.core.base_repository import BaseRepository
from app.core.exceptions import ValidationError
from app.modules.notifications.service import NotificationService


class TaskService:
    STATUSES = ["todo", "in_progress", "done", "blocked"]

    def __init__(self):
        self.repo = BaseRepository()

    def create(self, title, assignee_id, department_id, due_date, created_by):
        title = (title or "").strip()
        if not title or len(title) > 200:
            raise ValidationError("Tiêu đề công việc phải từ 1 đến 200 ký tự")
        assignee = self.repo.fetch_one("""
            SELECT u.id, u.full_name
            FROM users u
            WHERE u.id=%s AND u.status='active'
              AND EXISTS (
                  SELECT 1
                  FROM user_roles ur
                  JOIN roles r ON r.id=ur.role_id
                  WHERE ur.user_id=u.id
                    AND r.code IN ('manager','sales','cskh')
              )
        """, (assignee_id,))
        if not assignee:
            raise ValidationError("Người nhận công việc phải là nhân sự đang hoạt động")
        if department_id and not self.repo.fetch_one(
            "SELECT id FROM departments WHERE id=%s AND status='active'",
            (department_id,),
        ):
            raise ValidationError("Bộ phận không tồn tại hoặc đã ngừng hoạt động")
        with self.repo.cursor() as cur:
            cur.execute("""
                INSERT INTO tasks(title, assignee_id, department_id, due_date, created_by)
                VALUES (%s,%s,%s,%s,%s)
            """, (title, assignee_id, department_id, due_date, created_by))
            task_id = cur.lastrowid
            cur.execute("""
                SELECT DISTINCT u.id
                FROM users u
                JOIN user_roles ur ON ur.user_id=u.id
                JOIN roles r ON r.id=ur.role_id
                WHERE u.status='active' AND r.code IN ('admin','sales','cskh')
            """)
            message = f"“{title}” đã được giao cho {assignee['full_name']}."
            for recipient in cur.fetchall():
                NotificationService.insert_for_user(
                    cur,
                    recipient["id"],
                    "task",
                    "Công việc mới được giao",
                    message,
                    "/notifications/",
                )
        return task_id

    def board(self, assignee_id=None):
        sql = """
            SELECT t.*, u.username AS assignee, d.name AS department
            FROM tasks t LEFT JOIN users u ON t.assignee_id = u.id
            LEFT JOIN departments d ON t.department_id = d.id
        """
        params = ()
        if assignee_id is not None:
            sql += " WHERE t.assignee_id=%s"
            params = (assignee_id,)
        sql += " ORDER BY t.created_at DESC LIMIT 200"
        rows = self.repo.fetch_all(sql, params)
        board = {s: [] for s in self.STATUSES}
        for r in rows:
            board.setdefault(r["status"], []).append(r)
        return board

    def update_status(self, task_id, status, assignee_id):
        if status not in self.STATUSES:
            raise ValidationError("Trạng thái công việc không hợp lệ")
        transitions = {
            "todo": {"in_progress", "blocked"},
            "in_progress": {"done", "blocked"},
            "blocked": {"todo", "in_progress"},
            "done": set(),
        }
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT status FROM tasks
                WHERE id=%s AND assignee_id=%s
                FOR UPDATE
            """, (task_id, assignee_id))
            task = cur.fetchone()
            if not task:
                raise ValidationError("Không tìm thấy công việc được giao cho bạn")
            if status != task["status"] and status not in transitions[task["status"]]:
                raise ValidationError("Không thể chuyển sang trạng thái công việc này")
            cur.execute(
                "UPDATE tasks SET status=%s WHERE id=%s",
                (status, task_id),
            )

    def list_users(self):
        return self.repo.fetch_all("""
            SELECT u.id, u.username,
                   COALESCE(
                       GROUP_CONCAT(DISTINCT r.code ORDER BY r.code SEPARATOR ', '),
                       'customer'
                   ) AS role
            FROM users u
            LEFT JOIN user_roles ur ON ur.user_id = u.id
            LEFT JOIN roles r ON r.id = ur.role_id
            WHERE u.status='active'
              AND EXISTS (
                  SELECT 1
                  FROM user_roles staff_ur
                  JOIN roles staff_role ON staff_role.id=staff_ur.role_id
                  WHERE staff_ur.user_id=u.id
                    AND staff_role.code IN ('manager','sales','cskh')
              )
            GROUP BY u.id
            ORDER BY u.username
        """)

    def list_departments(self):
        return self.repo.fetch_all("""
            SELECT id, code, name
            FROM departments
            WHERE status='active'
            ORDER BY name
        """)