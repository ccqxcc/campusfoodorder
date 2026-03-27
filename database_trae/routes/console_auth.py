"""Web 管理台：登录校验（全局配置、业务统计等共用）"""
from __future__ import annotations

import secrets
from functools import wraps

from flask import redirect, render_template, request, session, url_for


def console_enabled() -> bool:
    from flask import current_app

    return bool(current_app.config.get("SETTINGS_CONSOLE_PASSWORD"))


def fresh_csrf() -> str:
    t = secrets.token_urlsafe(32)
    session["console_csrf"] = t
    session.modified = True
    return t


def check_csrf() -> bool:
    return secrets.compare_digest(
        request.form.get("_csrf") or "",
        session.get("console_csrf") or "",
    )


def console_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not console_enabled():
            return render_template("console/settings_disabled.html"), 503
        if not session.get("settings_console_ok"):
            return redirect(
                url_for("console_settings.login", next=request.path)
            )
        return view(*args, **kwargs)

    return wrapped
