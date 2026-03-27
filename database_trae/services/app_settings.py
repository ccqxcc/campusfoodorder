"""
应用全局业务配置：统一从 system_setting 表读取（带 short TTL 内存缓存），
缺省行由 settings_catalog + seed 补齐；后续 Web 管理台只需维护本服务与 catalog。
"""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from extensions import db
from models import SystemSetting
from settings_catalog import SETTINGS_CATALOG

_CACHE: dict[str, tuple[Any, float]] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_TTL_SEC = 30.0


def invalidate_setting_cache(key: str | None = None) -> None:
    """供写库路径（API、Flask-Admin）在更新后刷新缓存。"""
    with _CACHE_LOCK:
        if key is None:
            _CACHE.clear()
        else:
            _CACHE.pop(key, None)


def _coerce(raw: str, typ: str) -> Any:
    t = (typ or "string").lower()
    if t == "string":
        return raw
    if t == "int":
        return int(raw)
    if t == "float":
        return float(raw)
    if t == "bool":
        s = raw.strip().lower()
        if s in ("1", "true", "yes", "on"):
            return True
        if s in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"无效布尔值: {raw}")
    if t == "json":
        return json.loads(raw)
    return raw


def _validate_value(key: str, raw: str) -> str:
    if key not in SETTINGS_CATALOG:
        raise KeyError(f"未知配置键: {key}")
    spec = SETTINGS_CATALOG[key]
    typ = spec["type"]
    s = str(raw).strip() if raw is not None else ""
    if typ == "string":
        mx = spec.get("max_len", 512)
        if len(s) > mx:
            raise ValueError(f"{key} 长度不得超过 {mx}")
        return s
    if typ in ("int", "float"):
        v = float(s) if typ == "float" else int(float(s))
        lo, hi = spec.get("min"), spec.get("max")
        if lo is not None and v < lo:
            raise ValueError(f"{key} 不得小于 {lo}")
        if hi is not None and v > hi:
            raise ValueError(f"{key} 不得大于 {hi}")
        return str(int(v)) if typ == "int" else str(v)
    if typ == "bool":
        try:
            b = _coerce(s, "bool")
        except ValueError as ex:
            raise ValueError(f"{key}: {ex}") from ex
        return "true" if b else "false"
    if typ == "json":
        json.loads(s)
        return s
    return s


def get_setting_raw(key: str) -> str:
    """返回库中或未插入时的 catalog 默认字符串。"""
    if key not in SETTINGS_CATALOG:
        raise KeyError(f"未知配置键: {key}")
    row = SystemSetting.query.filter_by(key=key).first()
    if row and row.value is not None and str(row.value).strip() != "":
        return str(row.value).strip()
    return str(SETTINGS_CATALOG[key]["default"])


def get_setting(key: str, *, use_cache: bool = True) -> Any:
    """读取单项并做类型转换（带缓存）。"""
    if key not in SETTINGS_CATALOG:
        raise KeyError(f"未知配置键: {key}")
    spec = SETTINGS_CATALOG[key]
    typ = spec["type"]

    if use_cache:
        now = time.monotonic()
        with _CACHE_LOCK:
            ent = _CACHE.get(key)
            if ent is not None:
                val, ts = ent
                if now - ts < _CACHE_TTL_SEC:
                    return val

    raw = get_setting_raw(key)
    val = _coerce(raw, typ)

    if use_cache:
        with _CACHE_LOCK:
            _CACHE[key] = (val, time.monotonic())
    return val


def set_setting(key: str, value: Any, *, commit: bool = True) -> str:
    """校验并写入；value 可为 Python 对象（json/bool）或字符串。"""
    if key not in SETTINGS_CATALOG:
        raise KeyError(f"未知配置键: {key}")
    spec = SETTINGS_CATALOG[key]
    typ = spec["type"]
    if typ == "json" and not isinstance(value, str):
        raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    elif typ == "bool" and isinstance(value, bool):
        raw = "true" if value else "false"
    else:
        raw = str(value).strip()
    validated = _validate_value(key, raw)
    row = SystemSetting.query.filter_by(key=key).first()
    if not row:
        desc = spec.get("description")
        row = SystemSetting(key=key, value=validated, description=desc)
        db.session.add(row)
    else:
        row.value = validated
        if row.description is None and spec.get("description"):
            row.description = spec.get("description")
    if commit:
        db.session.commit()
    invalidate_setting_cache(key)
    return validated


def seed_missing_settings(app=None) -> int:
    """为 catalog 中缺失的行插入默认值；返回新建行数。"""
    from flask import current_app

    if app is None:
        app = current_app
    if app and app.config.get("TESTING"):
        return 0
    n = 0
    try:
        for key, spec in SETTINGS_CATALOG.items():
            exists = SystemSetting.query.filter_by(key=key).first()
            if exists:
                continue
            db.session.add(
                SystemSetting(
                    key=key,
                    value=str(spec["default"]),
                    description=spec.get("description"),
                )
            )
            n += 1
        if n:
            db.session.commit()
            print(f"[app_settings] 已 seed {n} 条 system_setting 默认行")
    except Exception as e:
        db.session.rollback()
        print(f"[app_settings] seed 跳过或失败: {e}")
    return n


def build_app_config_api_dict() -> dict:
    """组装 GET /api/config/app 的 data（与小程序历史字段兼容）。"""
    features = get_setting("features_json")
    payment_methods = get_setting("payment_methods_json")
    if not isinstance(features, dict):
        features = json.loads(SETTINGS_CATALOG["features_json"]["default"])
    if not isinstance(payment_methods, list):
        payment_methods = json.loads(SETTINGS_CATALOG["payment_methods_json"]["default"])

    return {
        "app_name": get_setting("app_name"),
        "version": get_setting("app_version"),
        "contact_email": get_setting("contact_email"),
        "customer_service_phone": get_setting("customer_service_phone"),
        "api_base_url": get_setting("api_base_url"),
        "group_order_timeout_hours": float(get_setting("group_order_timeout_hours")),
        "group_expire_check_interval_sec": int(
            get_setting("group_expire_check_interval_sec")
        ),
        "platform_commission_rate_percent": float(
            get_setting("platform_commission_rate_percent")
        ),
        "features": features,
        "payment_methods": payment_methods,
    }


def list_settings_for_admin() -> list[dict]:
    """扁平列表，供内部 API / 未来 Web 管理台列表页。"""
    out = []
    for key in SETTINGS_CATALOG:
        spec = SETTINGS_CATALOG[key]
        row = SystemSetting.query.filter_by(key=key).first()
        out.append(
            {
                "key": key,
                "value": get_setting_raw(key),
                "description": (row.description if row else None)
                or spec.get("description"),
                "type": spec["type"],
                "default": spec["default"],
            }
        )
    return out
