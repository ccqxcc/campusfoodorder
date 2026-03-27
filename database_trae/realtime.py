"""
WebSocket 轻量推送层（商家端 / 用户端订阅）。

使用 flask-sock 提供原生 WebSocket（非 socket.io），前端可通过 wx.connectSocket 连接。

多实例 / 多 worker：设置环境变量 REDIS_URL 后，notify_* 通过 Redis Pub/Sub 广播，
每个进程只向「本进程内」已注册的 WebSocket 连接发送，从而跨 gunicorn worker 送达客户端。

推送事件：
    - order_created: 新订单创建/拼单支付成功后生成订单
    - order_status_changed: 订单状态变化（商家/用户侧可订阅）
    - order_settlement_updated: 订单分账新增或后台修改（Web 管理台 /ws/console 订阅）
"""

import json
import os
import threading

import jwt
from flask import current_app, request, session
from flask_sock import Sock

sock = Sock()

_redis_client = None
_pubsub_channel = None
_subscriber_thread: threading.Thread | None = None
_subscriber_lock = threading.Lock()

# merchant_id -> set(ws)
_merchant_connections = {}
# user_id -> set(ws)
_user_connections = {}
# Web 管理台账务页等，凭会话登录；见 /ws/console
_console_connections = set()
_lock = threading.Lock()


def init_sock(app):
    sock.init_app(app)


def init_realtime_bus(app):
    """
    启动 Redis 订阅线程（非 TESTING 且配置了 REDIS_URL）。
    使用 gunicorn 时建议 preload_app=False，或在 fork 后各 worker 独立 create_app。
    """
    global _redis_client, _pubsub_channel, _subscriber_thread

    if app.config.get("TESTING"):
        return

    url = app.config.get("REDIS_URL")
    if not url:
        return

    try:
        import redis
    except ImportError:
        print("[realtime] 未安装 redis 包，跳过多实例 WS 通道（pip install redis）")
        return

    channel = app.config.get("REALTIME_PUBSUB_CHANNEL") or "campus_food:realtime"

    with _subscriber_lock:
        if _subscriber_thread and _subscriber_thread.is_alive():
            return
        try:
            client = redis.from_url(url, decode_responses=True)
            client.ping()
        except Exception as e:
            print("[realtime] Redis 不可用，退回单进程 WS:", e)
            return

        _redis_client = client
        _pubsub_channel = channel

        def _listen():
            pubsub = _redis_client.pubsub()
            pubsub.subscribe(channel)
            for item in pubsub.listen():
                if item["type"] != "message":
                    continue
                try:
                    env = json.loads(item["data"])
                except (TypeError, json.JSONDecodeError):
                    continue
                # 本进程 notify_* 已直发过本地 WS，忽略 Redis 回环，避免重复（fork 后各 worker pid 不同，不误伤他机）
                try:
                    opid = env.get("origin_pid")
                    if opid is not None and int(opid) == os.getpid():
                        continue
                except (TypeError, ValueError):
                    pass
                scope = env.get("scope")
                if scope == "merchant":
                    mid = env.get("merchant_id")
                    if mid is None:
                        continue
                    _deliver_local_merchant(int(mid), env.get("body"))
                elif scope == "user":
                    uid = env.get("user_id")
                    if uid is None:
                        continue
                    _deliver_local_user(int(uid), env.get("body"))
                elif scope == "console":
                    _deliver_local_console(env.get("body"))

        t = threading.Thread(target=_listen, name="realtime-redis-sub", daemon=True)
        t.start()
        _subscriber_thread = t


def _decode_payload(token: str):
    if not token:
        return None
    try:
        return jwt.decode(
            token, current_app.config["SECRET_KEY"], algorithms=["HS256"]
        )
    except Exception:
        return None


def _verify_merchant_id(token: str):
    payload = _decode_payload(token)
    if not payload:
        return None
    merchant_id = payload.get("merchant_id")
    if merchant_id is None:
        return None
    try:
        return int(merchant_id)
    except Exception:
        return None


def _verify_user_id(token: str):
    payload = _decode_payload(token)
    if not payload:
        return None
    user_id = payload.get("user_id")
    if user_id is None:
        return None
    try:
        return int(user_id)
    except Exception:
        return None


@sock.route("/ws/merchant")
def merchant_ws(ws):
    """
    商家 WebSocket 连接。
    URL 参数：?token=BearerToken
    """
    token = request.args.get("token", "")
    merchant_id = _verify_merchant_id(token)
    if not merchant_id:
        try:
            ws.close()
        except Exception:
            pass
        return

    with _lock:
        _merchant_connections.setdefault(merchant_id, set()).add(ws)

    try:
        ws.send(json.dumps({"event": "connected"}))
        while True:
            msg = ws.receive()
            if msg is None:
                break
            if msg == "ping":
                try:
                    ws.send(json.dumps({"event": "pong"}))
                except Exception:
                    pass
    finally:
        with _lock:
            conns = _merchant_connections.get(merchant_id)
            if conns and ws in conns:
                conns.remove(ws)
                if not conns:
                    _merchant_connections.pop(merchant_id, None)


@sock.route("/ws/user")
def user_ws(ws):
    """
    用户 WebSocket 连接。
    URL 参数：?token=BearerToken
    """
    token = request.args.get("token", "")
    user_id = _verify_user_id(token)
    if not user_id:
        try:
            ws.close()
        except Exception:
            pass
        return

    with _lock:
        _user_connections.setdefault(user_id, set()).add(ws)

    try:
        ws.send(json.dumps({"event": "connected"}))
        while True:
            msg = ws.receive()
            if msg is None:
                break
            if msg == "ping":
                try:
                    ws.send(json.dumps({"event": "pong"}))
                except Exception:
                    pass
    finally:
        with _lock:
            conns = _user_connections.get(user_id)
            if conns and ws in conns:
                conns.remove(ws)
                if not conns:
                    _user_connections.pop(user_id, None)


@sock.route("/ws/console")
def console_ws(ws):
    """
    管理台 WebSocket（拼单账务等实时刷新）。
    依赖浏览器已登录管理台（Cookie 会话 settings_console_ok），同站连接自动携带。
    """
    if not current_app.config.get("SETTINGS_CONSOLE_PASSWORD"):
        try:
            ws.close()
        except Exception:
            pass
        return
    if not session.get("settings_console_ok"):
        try:
            ws.close()
        except Exception:
            pass
        return

    with _lock:
        _console_connections.add(ws)

    try:
        ws.send(json.dumps({"event": "connected", "data": {"scope": "console"}}))
        while True:
            msg = ws.receive()
            if msg is None:
                break
            if msg == "ping":
                try:
                    ws.send(json.dumps({"event": "pong"}))
                except Exception:
                    pass
    finally:
        with _lock:
            if ws in _console_connections:
                _console_connections.discard(ws)


def _deliver_local_console(message: str):
    if not message:
        return
    with _lock:
        targets = list(_console_connections)
    for conn in targets:
        try:
            conn.send(message)
        except Exception:
            with _lock:
                _console_connections.discard(conn)


def _deliver_local_merchant(merchant_id: int, message: str):
    if not message:
        return
    with _lock:
        targets = list(_merchant_connections.get(int(merchant_id), set()))
    for ws in targets:
        try:
            ws.send(message)
        except Exception:
            with _lock:
                conns = _merchant_connections.get(int(merchant_id))
                if conns and ws in conns:
                    conns.remove(ws)
                    if not conns:
                        _merchant_connections.pop(int(merchant_id), None)


def _deliver_local_user(user_id: int, message: str):
    if not message:
        return
    with _lock:
        targets = list(_user_connections.get(int(user_id), set()))
    for ws in targets:
        try:
            ws.send(message)
        except Exception:
            with _lock:
                conns = _user_connections.get(int(user_id))
                if conns and ws in conns:
                    conns.remove(ws)
                    if not conns:
                        _user_connections.pop(int(user_id), None)


def _publish_redis(scope: str, entity_id: int, body: str) -> int:
    """
    返回 Redis publish 的订阅者数量；无 Redis 时返回 -1。
    其它 worker 通过订阅线程收到 envelope 后向本机 WS 投递；本机已在 notify_* 中直发过连接。
    """
    global _redis_client, _pubsub_channel
    if not _redis_client or not _pubsub_channel:
        return -1
    payload = {"scope": scope, "body": body, "origin_pid": os.getpid()}
    if scope == "merchant":
        payload["merchant_id"] = entity_id
    else:
        payload["user_id"] = entity_id
    envelope = json.dumps(payload)
    try:
        n = _redis_client.publish(_pubsub_channel, envelope)
        return int(n) if n is not None else 0
    except Exception:
        return 0


def notify_merchant(merchant_id: int, event: str, data: dict):
    """向某商家所有已连接客户端推送事件（多实例时经 Redis 广播）。"""
    if merchant_id is None:
        return

    message = json.dumps({"event": event, "data": data})
    mid = int(merchant_id)

    _deliver_local_merchant(mid, message)
    if _redis_client and _pubsub_channel:
        _publish_redis("merchant", mid, message)


def notify_user(user_id: int, event: str, data: dict):
    """向某用户所有已连接客户端推送事件（多实例时经 Redis 广播）。"""
    if user_id is None:
        return

    message = json.dumps({"event": event, "data": data})
    uid = int(user_id)

    _deliver_local_user(uid, message)
    if _redis_client and _pubsub_channel:
        _publish_redis("user", uid, message)


def notify_console(event: str, data: dict):
    """
    向所有已连接的 Web 管理台客户端推送（分账更新等）。
    多实例时经 Redis 广播；本 worker 在发布前已对当前进程连接直发，
    订阅线程通过 origin_pid 忽略回环。
    """
    message = json.dumps({"event": event, "data": data})
    _deliver_local_console(message)
    if not _redis_client or not _pubsub_channel:
        return
    envelope = json.dumps(
        {"scope": "console", "body": message, "origin_pid": os.getpid()}
    )
    try:
        _redis_client.publish(_pubsub_channel, envelope)
    except Exception:
        pass
