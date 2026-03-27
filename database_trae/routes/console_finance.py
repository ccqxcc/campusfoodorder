"""Web 管理台：拼单账务（订单分账）"""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from routes.console_auth import (
    check_csrf,
    console_login_required,
    fresh_csrf,
)
from services.console_settlement_report import (
    settlements_detail_in_period,
    settlements_totals_in_period,
)
from services.console_time_range import get_console_time_range_from_request

bp = Blueprint("console_finance", __name__, url_prefix="/console/finance")


@bp.route("/")
@console_login_required
def settlements_page():
    tr = get_console_time_range_from_request()
    start_utc = tr["start_utc"]
    end_utc = tr["end_utc"]
    period = tr["period"]
    period_label = tr["period_label"]

    totals = settlements_totals_in_period(start_utc, end_utc)
    rows = settlements_detail_in_period(start_utc, end_utc)

    form_start_date = tr["start_date"]
    form_end_date = tr["end_date"]

    return render_template(
        "console/settlements.html",
        period=period,
        period_label=period_label,
        start_utc=start_utc,
        end_utc=end_utc,
        start_date=tr["start_date"],
        end_date=tr["end_date"],
        form_start_date=form_start_date,
        form_end_date=form_end_date,
        totals=totals,
        rows=rows,
        nav_finance="active",
        nav_period="custom" if period in ("custom", "all") else period,
        csrf_token=fresh_csrf(),
    )


@bp.route("/backfill-settlements", methods=["POST"])
@console_login_required
def backfill_settlements_action():
    """为已完成但缺 order_settlement 的订单补账（含历史确认收货单）。"""
    if not check_csrf():
        flash("会话失效，请返回账务页重试", "error")
        return redirect(url_for("console_finance.settlements_page"))

    from services.order_settlement import backfill_missing_settlements_for_completed_orders

    try:
        n = backfill_missing_settlements_for_completed_orders(
            commit=True, notify_console_flag=False
        )
        flash(f"已补充 {n} 笔订单的分账记录；分账时间优先取「确认收货」时间线。", "success")
    except Exception as ex:
        flash(f"补账失败：{ex}", "error")

    if request.form.get("return_all") == "1":
        return redirect(
            url_for("console_finance.settlements_page", range_query=1)
        )
    rs = request.form.get("return_start", "").strip()
    re_end = request.form.get("return_end", "").strip()
    if rs and re_end:
        return redirect(
            url_for(
                "console_finance.settlements_page",
                range_query=1,
                start_date=rs,
                end_date=re_end,
            )
        )
    return redirect(url_for("console_finance.settlements_page", period="day"))
