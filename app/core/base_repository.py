from contextlib import contextmanager
from app.core.database import get_conn


class BaseRepository:
    @contextmanager
    def cursor(self, dictionary=True):
        conn = get_conn()
        cur = conn.cursor(dictionary=dictionary)
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()

    def fetch_all(self, sql, params=()):
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def fetch_one(self, sql, params=()):
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def execute(self, sql, params=()):
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.lastrowid