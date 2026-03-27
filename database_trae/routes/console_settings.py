"""
Web 管理台：维护 system_setting（与 settings_catalog 对齐），走 set_setting 统一校验与缓存失效。

访问前缀 /console/settings ，需配置 SETTINGS_CONSOLE_PASSWORD 或 INTERNAL_CONFIG_KEY。
"""
from __future__ import annotations

import json
import secrets
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from routes.console_auth import check_csrf, console_enabled, console_login_required, fresh_csrf

bp = Blueprint("console_settings", __name__, url_prefix="/console/settings")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if not console_enabled():
        return render_template("console/settings_disabled.html"), 503
    if session.get("settings_console_ok"):
        return redirect(url_for("console_settings.setting_list"))

    if request.method == "POST":
        if not check_csrf():
            flash("会话已过期，请刷新页面重试", "error")
            return render_template(
                "console/settings_login.html",
                csrf_token=fresh_csrf(),
            )
        pw = (request.form.get("password") or "").strip()
        expect = current_app.config.get("SETTINGS_CONSOLE_PASSWORD") or ""
        if pw and expect and secrets.compare_digest(pw, expect):
            session.permanent = True
            session["settings_console_ok"] = True
            fresh_csrf()
            nxt = request.args.get("next") or url_for("console_settings.setting_list")
            if nxt.startswith("/"):
                return redirect(nxt)
            return redirect(url_for("console_settings.setting_list"))
        flash("口令错误", "error")

    return render_template(
        "console/settings_login.html",
        csrf_token=fresh_csrf(),
    )


@bp.route("/logout", methods=["GET"])
def logout():
    session.pop("settings_console_ok", None)
    session.pop("console_csrf", None)
    return redirect(url_for("console_settings.login"))


@bp.route("/")
@console_login_required
def setting_list():
    from services.app_settings import list_settings_for_admin

    rows = list_settings_for_admin()
    return render_template(
        "console/settings_list.html",
        rows=rows,
        nav_settings="active",
        nav_period="day",
    )


@bp.route("/edit/<key>", methods=["GET", "POST"])
@console_login_required
def setting_edit(key):
    from settings_catalog import SETTINGS_CATALOG
    from services.app_settings import get_setting_raw, set_setting

    if key not in SETTINGS_CATALOG:
        flash(f"未知配置键: {key}", "error")
        return redirect(url_for("console_settings.setting_list"))

    spec = SETTINGS_CATALOG[key]
    if request.method == "POST":
        if not check_csrf():
            flash("会话已过期，请重试", "error")
            return redirect(url_for("console_settings.setting_edit", key=key))
        raw = request.form.get("value")
        if raw is None:
            raw = ""
        try:
            set_setting(key, raw, commit=True)
            flash("已保存", "success")
            return redirect(url_for("console_settings.setting_list"))
        except Exception as ex:
            flash(str(ex), "error")

    raw = get_setting_raw(key)
    if spec["type"] == "json":
        try:
            display_value = json.dumps(
                json.loads(raw), ensure_ascii=False, indent=2
            )
        except json.JSONDecodeError:
            display_value = raw
    else:
        display_value = raw

    return render_template(
        "console/settings_edit.html",
        key=key,
        spec=spec,
        value=display_value,
        csrf_token=fresh_csrf(),
        nav_settings="active",
        nav_period="day",
    )
