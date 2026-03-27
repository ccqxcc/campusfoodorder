"""Flask 应用工厂：配置、扩展、Blueprint、WebSocket、数据库初始化"""
import datetime
import os
from pathlib import Path

import yaml
from flask import Flask, jsonify, render_template_string
from flask_cors import CORS

from auth import api_response
from extensions import db


def create_app():
    app = Flask(__name__)
    CORS(app, resources={r"/*": {"origins": "*"}})

    testing = os.environ.get("APP_TESTING") == "1"

    app.config["SECRET_KEY"] = os.environ.get(
        "SECRET_KEY", "dev_key_please_change_in_production"
    )
    app.config["TESTING"] = testing
    app.config["SQLALCHEMY_DATABASE_URI"] = (
        os.environ.get("TEST_DATABASE_URI", "sqlite:///:memory:")
        if testing
        else "sqlite:///campus_food.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_EXPIRATION_DELTA"] = datetime.timedelta(days=7)

    _uploads = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
    app.config["UPLOAD_FOLDER"] = _uploads
    os.makedirs(_uploads, exist_ok=True)

    app.config["ENABLE_TEST_USER_PASSWORD_AUTH"] = os.environ.get(
        "ENABLE_TEST_USER_PASSWORD_AUTH", "1"
    ).strip().lower() in ("1", "true", "yes", "on")

    # 多实例 WebSocket：设置 REDIS_URL 后通过 Redis Pub/Sub 广播，各 worker 仅向本机连接推送
    app.config["REDIS_URL"] = (os.environ.get("REDIS_URL") or "").strip() or None
    app.config["REALTIME_PUBSUB_CHANNEL"] = os.environ.get(
        "REALTIME_PUBSUB_CHANNEL", "campus_food:realtime"
    )

    # 业务向超时参数以 DB system_setting + settings_catalog 为准；
    # 环境变量仅作拼单扫描间隔在极端读库失败时的兜底（见 before_request）。
    try:
        app.config["GROUP_ORDER_TIMEOUT_HOURS"] = float(
            os.environ.get("GROUP_ORDER_TIMEOUT_HOURS", "24")
        )
    except ValueError:
        app.config["GROUP_ORDER_TIMEOUT_HOURS"] = 24.0
    try:
        app.config["GROUP_EXPIRE_CHECK_INTERVAL_SEC"] = int(
            os.environ.get("GROUP_EXPIRE_CHECK_INTERVAL_SEC", "120")
        )
    except ValueError:
        app.config["GROUP_EXPIRE_CHECK_INTERVAL_SEC"] = 120
    app.config["INTERNAL_CONFIG_KEY"] = (
        os.environ.get("INTERNAL_CONFIG_KEY") or ""
    ).strip()
    # Web 全局配置管理台登录口令：优先 SETTINGS_CONSOLE_PASSWORD，否则与同 INTERNAL_CONFIG_KEY 复用（便于运维单一密钥）
    _console_pw = (os.environ.get("SETTINGS_CONSOLE_PASSWORD") or "").strip()
    if not _console_pw:
        _console_pw = app.config["INTERNAL_CONFIG_KEY"]
    app.config["SETTINGS_CONSOLE_PASSWORD"] = _console_pw
    app.config["PERMANENT_SESSION_LIFETIME"] = datetime.timedelta(hours=8)

    db.init_app(app)

    # 注册模型元数据（须在 create_all 之前）
    import models  # noqa: F401

    from routes import register_blueprints

    register_blueprints(app)

    from realtime import init_realtime_bus, init_sock

    init_sock(app)
    init_realtime_bus(app)

    from models.sqlite_fixes import init_db_tables

    init_db_tables(app)

    _docs_dir = Path(__file__).resolve().parent / "docs"
    _openapi_path = _docs_dir / "openapi.yaml"

    @app.route("/api/openapi.json")
    def serve_openapi_json():
        if not _openapi_path.is_file():
            return api_response(code=404, message="OpenAPI 描述文件不存在")
        with open(_openapi_path, encoding="utf-8") as f:
            spec = yaml.safe_load(f)
        return jsonify(spec)

    @app.route("/api/docs")
    def api_docs():
        return render_template_string(
            """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<title>校园拼单 API 文档</title>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
</head><body>
<redoc spec-url="/api/openapi.json"></redoc>
<script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
</body></html>"""
        )

    @app.route("/")
    def index():
        return """
    <html>
    <head>
        <title>校园外卖拼单平台API</title>
        <meta charset="utf-8" />
        <style>
            body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 20px; max-width: 800px; margin: 0 auto; }
            h1 { color: #333; border-bottom: 1px solid #eee; padding-bottom: 10px; }
            h2 { color: #444; margin-top: 30px; }
            ul { padding-left: 20px; }
            li { margin-bottom: 10px; }
            code { background: #f4f4f4; padding: 2px 5px; border-radius: 3px; }
            .api-section { margin-bottom: 40px; }
        </style>
    </head>
    <body>
        <h1>校园外卖拼单平台 API 服务</h1>
        <p>后端服务已正常运行。大部分 <code>/api/...</code> 接口需要携带登录获取的 Bearer Token。</p>
        <p>Web 管理台（需口令）：<a href="/console/settings/">全局业务配置</a> · <a href="/console/stats/">拼单业务统计</a> · <a href="/console/finance/">拼单账务信息</a></p>
        <p><a href="/api/docs">OpenAPI 文档（Redoc）</a> · <a href="/api/openapi.json">openapi.json</a></p>
        <p>多 worker WebSocket：设置环境变量 <code>REDIS_URL</code>（如 <code>redis://127.0.0.1:6379/0</code>）；gunicorn 建议 <code>preload_app=False</code> 或在 fork 后各 worker 独立建连。</p>

        <div class="api-section">
            <h2>用户端主要接口</h2>
            <ul>
                <li><code>POST /api/user/login</code> - 用户微信登录（无需 Token）</li>
                <li><code>POST /api/user/register/password</code> - 测试环境：用户名密码注册（无需 Token；需开启环境变量 <code>ENABLE_TEST_USER_PASSWORD_AUTH</code>，Body：<code>username</code>、<code>password</code>、可选 <code>nickname</code>）</li>
                <li><code>POST /api/user/login/password</code> - 测试环境：用户名密码登录（无需 Token；同上开关；Body：<code>username</code>、<code>password</code>；返回格式与微信登录一致）</li>
                <li><code>GET /api/user/info</code> - 获取用户信息</li>
                <li><code>GET /api/user/merchants/recent</code> - 最近下过单的商家（需 Token；Query：<code>limit</code> 默认 2，最大 10）</li>
                <li><code>GET /api/merchants</code> - 获取商家列表</li>
                <li><code>GET /api/group_orders/nearby</code> - 获取附近拼单</li>
                <li><code>GET /api/orders</code> - 获取订单列表</li>
            </ul>
        </div>

        <div class="api-section">
            <h2>商家端主要接口</h2>
            <ul>
                <li><code>POST /api/merchant/login</code> - 商家登录（无需 Token）</li>
                <li><code>GET /api/merchant/info</code> - 获取商家信息</li>
                <li><code>GET /api/merchant/food/categories</code> - 获取菜品分类</li>
                <li><code>GET /api/merchant/food/items</code> - 获取菜品列表</li>
                <li><code>GET /api/merchant/orders</code> - 获取订单列表</li>
            </ul>
        </div>
    </body>
    </html>
    """

    @app.errorhandler(404)
    def handle_not_found_error(err):
        return api_response(code=404, message="您访问的资源不存在")

    @app.errorhandler(500)
    def handle_internal_server_error(err):
        return api_response(code=500, message="服务器内部错误，请稍后重试")

    import time as _time

    @app.before_request
    def _throttled_expire_stale_group_orders():
        if app.config.get("TESTING"):
            return
        try:
            from services.app_settings import get_setting

            interval = int(get_setting("group_expire_check_interval_sec"))
        except Exception:
            interval = int(app.config.get("GROUP_EXPIRE_CHECK_INTERVAL_SEC", 120))
        now = _time.monotonic()
        last = getattr(app, "_group_expire_last_mono", 0.0)
        if now - last < interval:
            return
        app._group_expire_last_mono = now
        try:
            from services.group_order_expiry import expire_stale_group_orders

            expire_stale_group_orders()
        except Exception as ex:
            print(f"[expire_stale_group_orders] {ex}")

    return app
