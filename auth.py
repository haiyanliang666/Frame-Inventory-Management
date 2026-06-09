from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, flash, g, redirect, request, url_for


def create_token(user):
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user["user_id"],
        "org_id": user["org_id"],
        "role": user["role"],
        "email": user["email"],
        "org_name": user.get("org_name", ""),
        "iat": now,
        "exp": now + timedelta(hours=current_app.config["JWT_EXPIRES_HOURS"]),
    }
    return jwt.encode(
        payload,
        current_app.config["SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )


def decode_token(token):
    return jwt.decode(
        token,
        current_app.config["SECRET_KEY"],
        algorithms=[current_app.config["JWT_ALGORITHM"]],
    )


def get_token_from_request():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.removeprefix("Bearer ").strip()
    return request.cookies.get(current_app.config["JWT_COOKIE_NAME"])


def load_current_user():
    g.current_user = None
    token = get_token_from_request()
    if not token:
        return

    try:
        g.current_user = decode_token(token)
    except jwt.PyJWTError:
        g.current_user = None


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not g.get("current_user"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)

    return wrapped_view


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            user = g.get("current_user")
            if not user:
                flash("Please log in to continue.", "error")
                return redirect(url_for("main.login"))
            if user["role"] not in roles:
                flash("You do not have permission for that action.", "error")
                return redirect(url_for("main.dashboard"))
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


def current_org_id():
    return g.current_user["org_id"]


def current_role():
    return g.current_user["role"]
