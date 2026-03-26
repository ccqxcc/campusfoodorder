#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拼单 / 订单关键路径 E2E 冒烟脚本（纯 HTTP，不依赖小程序）

含：HTTP 状态码 + 业务 code 断言、订单 status 断言、JUnit 风格 JSON 报告（--report-json）。

用法示例：
  python scripts/e2e_group_order_flow.py --base-url http://127.0.0.1:5000 --pairs 2
  python scripts/e2e_group_order_flow.py --base-url http://127.0.0.1:5000 --pairs 2 --report-json ./e2e-report.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

# ---------------------------------------------------------------------------
# 错误与 HTTP 封装
# ---------------------------------------------------------------------------


class ApiError(RuntimeError):
    """携带 HTTP 与业务体，便于写入报告"""

    def __init__(
        self,
        message: str,
        *,
        http_status: Optional[int] = None,
        body: Any = None,
    ):
        super().__init__(message)
        self.http_status = http_status
        self.body = body


def _check(resp: requests.Response) -> Dict[str, Any]:
    try:
        body = resp.json()
    except Exception as e:
        raise ApiError(
            f"非 JSON 响应 HTTP {resp.status_code}: {resp.text[:500]}",
            http_status=resp.status_code,
            body=None,
        ) from e
    if body.get("code") != 200:
        raise ApiError(
            f"业务失败 code={body.get('code')} message={body.get('message')}",
            http_status=resp.status_code,
            body=body,
        )
    return body.get("data")


class Client:
    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.s = requests.Session()

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = "/" + path
        return self.base + path

    def json(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        json_body: Any = None,
    ) -> Any:
        h = {"Content-Type": "application/json"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        r = self.s.request(
            method,
            self._url(path),
            json=json_body,
            headers=h,
            timeout=self.timeout,
        )
        return _check(r)

    def get(self, path: str, *, token: Optional[str] = None, params: Optional[Dict[str, Any]] = None) -> Any:
        h: Dict[str, str] = {}
        if token:
            h["Authorization"] = f"Bearer {token}"
        r = self.s.get(self._url(path), headers=h, params=params or {}, timeout=self.timeout)
        return _check(r)

    def form(self, path: str, fields: Dict[str, str]) -> Any:
        r = self.s.post(self._url(path), data=fields, timeout=self.timeout)
        return _check(r)


# ---------------------------------------------------------------------------
# JUnit 风格 JSON 报告（扁平 testcase 列表 + 汇总）
# ---------------------------------------------------------------------------


class JUnitJsonReport:
    """
    输出结构示例（format=junit-json-1）::

        {
          "format": "junit-json-1",
          "testsuites": {
            "name": "...",
            "time": 12.34,
            "tests": 10,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "hostname": "...",
            "timestamp": "2026-03-18T12:00:00",
            "testcase": [ { "name", "classname", "time", "status" | "failure"|"error" } ]
          }
        }
    """

    def __init__(self, suite_name: str):
        self.suite_name = suite_name
        self._lock = threading.Lock()
        self._cases: List[Dict[str, Any]] = []
        self._t0 = time.perf_counter()

    def _append(self, case: Dict[str, Any]) -> None:
        with self._lock:
            self._cases.append(case)

    def run(
        self,
        classname: str,
        name: str,
        fn: Callable[[], Any],
        *,
        expect_http: int = 200,
        expect_code: int = 200,
    ) -> Any:
        t0 = time.perf_counter()
        elapsed = 0.0
        try:
            out = fn()
            elapsed = time.perf_counter() - t0
            self._append(
                {
                    "name": name,
                    "classname": classname,
                    "time": round(elapsed, 4),
                    "status": "passed",
                    "properties": {
                        "expected_http_status": expect_http,
                        "expected_body_code": expect_code,
                        "actual_http_status": expect_http,
                        "actual_body_code": expect_code,
                    },
                }
            )
            return out
        except ApiError as e:
            elapsed = time.perf_counter() - t0
            self._append(
                {
                    "name": name,
                    "classname": classname,
                    "time": round(elapsed, 4),
                    "status": "failure",
                    "failure": {
                        "type": "ApiError",
                        "message": str(e),
                        "expected": {"http_status": expect_http, "body.code": expect_code},
                        "actual": {
                            "http_status": e.http_status,
                            "body": e.body,
                        },
                    },
                }
            )
            raise
        except AssertionError as e:
            elapsed = time.perf_counter() - t0
            self._append(
                {
                    "name": name,
                    "classname": classname,
                    "time": round(elapsed, 4),
                    "status": "failure",
                    "failure": {
                        "type": "AssertionError",
                        "message": str(e),
                    },
                }
            )
            raise
        except Exception as e:
            elapsed = time.perf_counter() - t0
            self._append(
                {
                    "name": name,
                    "classname": classname,
                    "time": round(elapsed, 4),
                    "status": "error",
                    "error": {
                        "type": type(e).__name__,
                        "message": str(e),
                    },
                }
            )
            raise

    def assert_eq(
        self,
        classname: str,
        name: str,
        actual: Any,
        expected: Any,
        *,
        label: str = "value",
    ) -> None:
        t0 = time.perf_counter()
        if actual != expected:
            elapsed = time.perf_counter() - t0
            self._append(
                {
                    "name": name,
                    "classname": classname,
                    "time": round(elapsed, 6),
                    "status": "failure",
                    "failure": {
                        "type": "AssertionError",
                        "message": f"{label}: expected {expected!r}, got {actual!r}",
                        "expected": {label: expected},
                        "actual": {label: actual},
                    },
                }
            )
            raise AssertionError(f"{name}: {label} expected {expected!r}, got {actual!r}")
        elapsed = time.perf_counter() - t0
        self._append(
            {
                "name": name,
                "classname": classname,
                "time": round(elapsed, 6),
                "status": "passed",
                "properties": {"assert": label, "expected": expected, "actual": actual},
            }
        )

    def to_dict(self) -> Dict[str, Any]:
        total_time = time.perf_counter() - self._t0
        failures = sum(1 for c in self._cases if c.get("status") == "failure")
        errors = sum(1 for c in self._cases if c.get("status") == "error")
        skipped = sum(1 for c in self._cases if c.get("status") == "skipped")
        return {
            "format": "junit-json-1",
            "testsuites": {
                "name": self.suite_name,
                "hostname": socket.gethostname(),
                "timestamp": dt.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
                "time": round(total_time, 4),
                "tests": len(self._cases),
                "failures": failures,
                "errors": errors,
                "skipped": skipped,
                "testcase": self._cases,
            },
        }

    def add_info_case(self, classname: str, name: str, properties: Dict[str, Any]) -> None:
        """记录非 API 调用的通过项（如阶段耗时）"""
        self._append(
            {
                "name": name,
                "classname": classname,
                "time": 0.0,
                "status": "passed",
                "properties": properties,
            }
        )

    def write_json(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)


class ReportingClient:
    """对每次 API 调用记录一条 testcase"""

    def __init__(self, base_url: str, report: JUnitJsonReport, timeout: float = 30.0):
        self._c = Client(base_url, timeout)
        self._r = report

    @property
    def raw(self) -> Client:
        """底层 Session（并行任务内请自建 Client，勿在线程间共享）"""
        return self._c

    def json(
        self,
        method: str,
        path: str,
        *,
        token: Optional[str] = None,
        json_body: Any = None,
        case: Optional[str] = None,
        classname: str = "e2e.api",
    ) -> Any:
        name = case or f"{method} {path}"
        return self._r.run(
            classname,
            name,
            lambda: self._c.json(method, path, token=token, json_body=json_body),
        )

    def get(
        self,
        path: str,
        *,
        token: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        case: Optional[str] = None,
        classname: str = "e2e.api",
    ) -> Any:
        name = case or f"GET {path}"
        return self._r.run(
            classname,
            name,
            lambda: self._c.get(path, token=token, params=params),
        )

    def form(
        self,
        path: str,
        fields: Dict[str, str],
        *,
        case: Optional[str] = None,
        classname: str = "e2e.api",
    ) -> Any:
        name = case or f"POST(form) {path}"
        return self._r.run(classname, name, lambda: self._c.form(path, fields))


def _deadline_str(seconds_from_now: int) -> str:
    t = dt.datetime.now() + dt.timedelta(seconds=max(120, seconds_from_now))
    return t.strftime("%Y-%m-%d %H:%M:%S")


def _order_detail(rc: ReportingClient, token: str, order_id: int) -> Dict[str, Any]:
    return rc.get(f"/api/orders/{order_id}", token=token, case=f"GET /api/orders/{order_id}")


def _orders_list(rc: ReportingClient, token: str, **params: Any) -> List[Dict[str, Any]]:
    q = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if v is not None)
    data = rc.get("/api/orders", token=token, params=params, case=f"GET /api/orders?{q}" if q else "GET /api/orders")
    return data.get("orders") or []


# ---------------------------------------------------------------------------
# 业务流程
# ---------------------------------------------------------------------------


def step1_seed_merchants_and_foods(
    rc: ReportingClient,
    run_tag: str,
    n_merchants: int,
    dishes_per_merchant: int,
    password: str,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i in range(n_merchants):
        uname = f"e2e_m_{run_tag}_{i}"
        data = rc.form(
            "/api/merchant/register",
            {
                "username": uname,
                "password": password,
                "name": f"E2E食堂{i}",
                "address": f"测试路{i}号",
                "phone": f"1380000{i:04d}",
                "category": "快餐",
                "delivery_fee": "3",
                "min_price": "0",
            },
            case=f"step1_merchant_register_{i}",
            classname="e2e.step1",
        )
        mtoken = data["token"]
        mid = data["merchant"]["id"]
        cat = rc.json(
            "POST",
            "/api/merchant/food/categories",
            token=mtoken,
            json_body={"name": "E2E分类", "sort_order": 1},
            case=f"step1_category_{i}",
            classname="e2e.step1",
        )
        cid = cat["id"]
        food_ids: List[int] = []
        for d in range(dishes_per_merchant):
            item = rc.json(
                "POST",
                "/api/merchant/food/items",
                token=mtoken,
                json_body={
                    "name": f"新菜{d}_{run_tag}",
                    "price": float(10 + d),
                    "category_id": cid,
                    "description": "e2e",
                    "image_url": "",
                    "status": 1,
                },
                case=f"step1_food_m{i}_d{d}",
                classname="e2e.step1",
            )
            food_ids.append(item["id"])
        out.append({"merchant_id": mid, "token": mtoken, "category_id": cid, "food_ids": food_ids})
        print(f"[1] 商家 {uname} id={mid} 已上架 {dishes_per_merchant} 道菜")
    return out


def register_user(rc: ReportingClient, run_tag: str, idx: int, password: str) -> Tuple[str, str]:
    uname = f"e2e_u_{run_tag}_{idx}"
    data = rc.json(
        "POST",
        "/api/user/register/password",
        json_body={"username": uname, "password": password, "nickname": f"学生{idx}"},
        case=f"step2_user_register_{idx}",
        classname="e2e.step2",
    )
    return uname, data["token"]


def add_address(rc: ReportingClient, token: str, idx: int) -> int:
    data = rc.json(
        "POST",
        "/api/user/addresses",
        token=token,
        json_body={
            "name": "测",
            "phone": "13900000000",
            "campus": "东校区",
            "building": "1号楼",
            "room": "101",
            "is_default": True,
        },
        case=f"step2_address_{idx}",
        classname="e2e.step2",
    )
    return int(data["id"])


def one_group_order_for_merchant(
    c: Client,
    rep: Optional[JUnitJsonReport],
    merchant_bundle: Dict[str, Any],
    user_a_token: str,
    user_b_token: str,
    addr_a: int,
    addr_b: int,
    deadline_str: str,
    food_id_a: int,
    food_id_b: int,
    mi: int,
    parallel: bool,
) -> Dict[str, Any]:
    mid = merchant_bundle["merchant_id"]
    cls = "e2e.step2.parallel" if parallel else "e2e.step2"

    def wrap(name: str, fn: Callable[[], Any]) -> Any:
        if rep is None:
            return fn()
        return rep.run(cls, name, fn)

    create = wrap(
        f"group_create_m{mi}",
        lambda: c.json(
            "POST",
            "/api/group_orders",
            token=user_a_token,
            json_body={
                "merchant_id": mid,
                "address_id": addr_a,
                "required_persons": 2,
                "deadline": deadline_str,
                "items": [{"food_id": food_id_a, "quantity": 1}],
                "note": "e2e",
            },
        ),
    )
    gid = create["group_order_id"]
    wrap(
        f"group_join_m{mi}_gid{gid}",
        lambda: c.json(
            "POST",
            f"/api/group_orders/{gid}/join",
            token=user_b_token,
            json_body={"items": [{"food_id": food_id_b, "quantity": 1}]},
        ),
    )
    # 满员后须各自支付；全员付清后后端才 convert 并通知商家
    wrap(
        f"group_pay_a_m{mi}_gid{gid}",
        lambda: c.json(
            "POST",
            "/api/payment/create",
            token=user_a_token,
            json_body={
                "group_order_id": gid,
                "address_id": addr_a,
                "remark": "e2e",
            },
        ),
    )
    wrap(
        f"group_pay_b_m{mi}_gid{gid}",
        lambda: c.json(
            "POST",
            "/api/payment/create",
            token=user_b_token,
            json_body={
                "group_order_id": gid,
                "address_id": addr_b,
                "remark": "e2e",
            },
        ),
    )
    return {"group_order_id": gid, "merchant_id": mid}


def main() -> int:
    ap = argparse.ArgumentParser(description="校园拼单 E2E 关键路径（HTTP + JUnit JSON 报告）")
    ap.add_argument("--base-url", default="http://127.0.0.1:5000", help="Flask 根地址，不含 /api")
    ap.add_argument("--pairs", type=int, default=2, help="商家数量 = 拼单对数")
    ap.add_argument("--dishes-per-merchant", type=int, default=10, help="每家商家上架菜品数")
    ap.add_argument("--password", default="e2e_pass_123", help="测试密码（≥6 位）")
    ap.add_argument("--step2-deadline-seconds", type=int, default=3600, help="拼单截止时间")
    ap.add_argument("--parallel-step2", action="store_true", help="第 2 步并行发拼单")
    ap.add_argument(
        "--report-json",
        default="",
        help="JUnit 风格 JSON 报告输出路径（默认：不写文件，仅 stdout 摘要）",
    )
    args = ap.parse_args()

    run_tag = str(int(time.time()))[-8:]
    report = JUnitJsonReport("e2e_group_order_flow")
    rc = ReportingClient(args.base_url, report)

    n = args.pairs
    print(f"=== run_tag={run_tag} n={n} base={args.base_url} ===")

    exit_code = 0
    out_path = args.report_json.strip()
    try:
        merchants = step1_seed_merchants_and_foods(
            rc, run_tag, n, args.dishes_per_merchant, args.password
        )

        users: List[Tuple[str, int]] = []
        for ui in range(2 * n):
            uname, tok = register_user(rc, run_tag, ui, args.password)
            aid = add_address(rc, tok, ui)
            users.append((tok, aid))
            print(f"[2a] 用户 {uname} 已注册并添加地址 id={aid}")

        dl = _deadline_str(args.step2_deadline_seconds)

        t0 = time.monotonic()

        def job(mi: int) -> Dict[str, Any]:
            local = Client(args.base_url)
            tok_a, addr_a = users[2 * mi]
            tok_b, addr_b = users[2 * mi + 1]
            bundle = merchants[mi]
            fa = bundle["food_ids"][0]
            fb = bundle["food_ids"][1] if len(bundle["food_ids"]) > 1 else bundle["food_ids"][0]
            return one_group_order_for_merchant(
                local,
                report,
                bundle,
                tok_a,
                tok_b,
                addr_a,
                addr_b,
                dl,
                fa,
                fb,
                mi,
                parallel=True,
            )

        if args.parallel_step2:
            with ThreadPoolExecutor(max_workers=min(16, n)) as ex:
                futs = [ex.submit(job, mi) for mi in range(n)]
                for f in as_completed(futs):
                    f.result()
        else:
            for mi in range(n):
                tok_a, addr_a = users[2 * mi]
                tok_b, addr_b = users[2 * mi + 1]
                bundle = merchants[mi]
                fa = bundle["food_ids"][0]
                fb = bundle["food_ids"][1] if len(bundle["food_ids"]) > 1 else bundle["food_ids"][0]
                one_group_order_for_merchant(
                    rc.raw,
                    report,
                    bundle,
                    tok_a,
                    tok_b,
                    addr_a,
                    addr_b,
                    dl,
                    fa,
                    fb,
                    mi,
                    parallel=False,
                )

        dt_s = time.monotonic() - t0
        report.add_info_case(
            "e2e.step2",
            "step2_wall_clock_seconds",
            {"elapsed_seconds": round(dt_s, 4), "groups": n},
        )
        print(f"[2] 完成 {n} 个拼单成团，耗时 {dt_s:.2f}s")

        order_pairs: List[Tuple[int, int, int]] = []
        for mi in range(n):
            tok_a, _ = users[2 * mi]
            tok_b, _ = users[2 * mi + 1]
            mid = merchants[mi]["merchant_id"]
            oa = [o for o in _orders_list(rc, tok_a, status=1) if o.get("merchant", {}).get("id") == mid]
            ob = [o for o in _orders_list(rc, tok_b, status=1) if o.get("merchant", {}).get("id") == mid]
            report.assert_eq(
                "e2e.step2",
                f"pending_accept_count_m{mi}_userA",
                len(oa),
                1,
                label="orders_status1_for_merchant",
            )
            report.assert_eq(
                "e2e.step2",
                f"pending_accept_count_m{mi}_userB",
                len(ob),
                1,
                label="orders_status1_for_merchant",
            )
            oid_a, oid_b = oa[0]["id"], ob[0]["id"]
            report.assert_eq("e2e.step2", f"order_m{mi}_A_status", oa[0].get("status"), 1, label="order.status")
            report.assert_eq("e2e.step2", f"order_m{mi}_B_status", ob[0].get("status"), 1, label="order.status")
            order_pairs.append((mi, oid_a, oid_b))
            print(f"[2b] 商家{mid} 订单 userA={oid_a} userB={oid_b}")

        for mi, oid_a, oid_b in order_pairs:
            mtok = merchants[mi]["token"]
            tok_a_m, tok_b_m = users[2 * mi][0], users[2 * mi + 1][0]
            for oid in (oid_a, oid_b):
                tok_owner = tok_a_m if oid == oid_a else tok_b_m
                rc.json(
                    "POST",
                    f"/api/merchant/orders/{oid}/accept",
                    token=mtok,
                    json_body={},
                    case=f"step3_accept_m{mi}_o{oid}",
                    classname="e2e.step3",
                )
                d = _order_detail(rc, tok_owner, oid)
                report.assert_eq(
                    "e2e.step3",
                    f"after_accept_order_{oid}_status",
                    d.get("status"),
                    2,
                    label="order.status",
                )
                rc.json(
                    "POST",
                    f"/api/merchant/orders/{oid}/complete",
                    token=mtok,
                    json_body={},
                    case=f"step3_complete_m{mi}_o{oid}",
                    classname="e2e.step3",
                )
                d2 = _order_detail(rc, tok_owner, oid)
                report.assert_eq(
                    "e2e.step3",
                    f"after_complete_order_{oid}_status",
                    d2.get("status"),
                    3,
                    label="order.status",
                )
            print(f"[3] 商家 {merchants[mi]['merchant_id']} 已对订单 {oid_a},{oid_b} 接单并标记配送")

        for mi, oid_a, oid_b in order_pairs:
            tok_a, _ = users[2 * mi]
            tok_b, _ = users[2 * mi + 1]
            rc.json("POST", f"/api/orders/{oid_a}/confirm", token=tok_a, json_body={}, case=f"step4_confirm_a_m{mi}", classname="e2e.step4")
            rc.json("POST", f"/api/orders/{oid_b}/confirm", token=tok_b, json_body={}, case=f"step4_confirm_b_m{mi}", classname="e2e.step4")
            da = _order_detail(rc, tok_a, oid_a)
            db = _order_detail(rc, tok_b, oid_b)
            report.assert_eq("e2e.step4", f"after_confirm_{oid_a}_status", da.get("status"), 4, label="order.status")
            report.assert_eq("e2e.step4", f"after_confirm_{oid_b}_status", db.get("status"), 4, label="order.status")

            rc.json(
                "POST",
                f"/api/orders/{oid_a}/rate",
                token=tok_a,
                json_body={"rating": 5, "content": "e2e好评", "anonymous": False},
                case=f"step4_rate_a_m{mi}",
                classname="e2e.step4",
            )
            rc.json(
                "POST",
                f"/api/orders/{oid_b}/rate",
                token=tok_b,
                json_body={"rating": 5, "content": "e2e好评", "anonymous": False},
                case=f"step4_rate_b_m{mi}",
                classname="e2e.step4",
            )
            listed_a = _orders_list(rc, tok_a)
            row_a = next((x for x in listed_a if x["id"] == oid_a), None)
            report.assert_eq("e2e.step4", f"after_rate_{oid_a}_is_rated", row_a.get("is_rated") if row_a else None, True, label="is_rated")
            listed_b = _orders_list(rc, tok_b)
            row_b = next((x for x in listed_b if x["id"] == oid_b), None)
            report.assert_eq("e2e.step4", f"after_rate_{oid_b}_is_rated", row_b.get("is_rated") if row_b else None, True, label="is_rated")
            print(f"[4] 订单 {oid_a},{oid_b} 已确认并评价")

        print("=== E2E 全部步骤成功 ===")
    except (ApiError, AssertionError) as e:
        print("E2E 失败:", e, file=sys.stderr)
        exit_code = 1
    except Exception as e:
        print("E2E 未预期错误:", e, file=sys.stderr)
        exit_code = 2
    finally:
        summary = report.to_dict()["testsuites"]
        print(
            f"[报告摘要] tests={summary['tests']} failures={summary['failures']} "
            f"errors={summary['errors']} time={summary['time']}s"
        )
        if out_path:
            report.write_json(out_path)
            print(f"[报告] 已写入 {out_path}")
        if summary["failures"] or summary["errors"]:
            exit_code = max(exit_code, 1)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
