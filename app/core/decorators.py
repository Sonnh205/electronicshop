from functools import wraps
from flask import session, abort, redirect, url_for


def _require_active_session():
    user_id = session.get("user_id")
    if user_id is None:
        return False
    from app.modules.auth.repository import AuthRepository
    user = AuthRepository().find_by_id(user_id)
    if user and user["status"] == "active":
        return True
    session.clear()
    return False


def require_login(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not _require_active_session():
            return redirect(url_for("auth.login"))
        return f(*a, **kw)
    return wrapper


def require_role(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if not _require_active_session():
                return redirect(url_for("auth.login"))
            if session.get("role") not in roles:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco


def require_permission(*perm_codes):
    from app.modules.auth.repository import AuthRepository
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if not _require_active_session():
                return redirect(url_for("auth.login"))
            perms = {p["code"] for p in
                     AuthRepository().get_user_permissions(session["user_id"])}
            if not perms.intersection(perm_codes):
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco


def require_department(*departments):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if not _require_active_session():
                return redirect(url_for("auth.login"))
            if session.get("department") not in departments:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco