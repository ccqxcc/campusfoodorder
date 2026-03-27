"""Web 管理台：拼单 / 订单业务统计"""

from __future__ import annotations

from flask import Blueprint, render_template

from routes.console_auth import console_login_required
from services.console_platform_stats import (
    order_distinct_entities_in_period,
    orders_breakdown_in_period,
    platform_entity_counts,
)
from services.console_time_range import get_console_time_range_from_request

bp = Blueprint("console_statistics", __name__, url_prefix="/console/stats")


@bp.route("/")
@console_login_required
def stats_page():
    tr = get_console_time_range_from_request()
    start_utc = tr["start_utc"]
    end_utc = tr["end_utc"]
    period = tr["period"]
    period_label = tr["period_label"]

    entities = platform_entity_counts()
    entities_range = order_distinct_entities_in_period(start_utc, end_utc)
    breakdown = orders_breakdown_in_period(start_utc, end_utc)

    return render_template(
        "console/stats_orders.html",
        period=period,
        period_label=period_label,
        start_utc=start_utc,
        end_utc=end_utc,
        start_date=tr["start_date"],
        end_date=tr["end_date"],
        form_start_date=tr["start_date"],
        form_end_date=tr["end_date"],
        entities=entities,
        entities_range=entities_range,
        breakdown=breakdown,
        nav_stats="active",
        nav_period="custom" if period in ("custom", "all") else period,
    )
