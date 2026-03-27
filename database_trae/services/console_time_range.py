"""管理台报表：从请求参数解析统计时间范围（快捷周期或自定义日期）。"""
from __future__ import annotations

from flask import flash, request

from services.console_platform_stats import (
    ALL_HISTORY_END_UTC,
    ALL_HISTORY_START_UTC,
    parse_custom_range_bounds_utc,
    period_bounds_utc,
)


def get_console_time_range_from_request():
    """
    GET 参数说明：
    - 快捷：period=day|week|month（默认 day），不要求日期框。
    - 表单「查询汇总」须带 range_query=1：
      · 同时填 start_date、end_date（YYYY-MM-DD，东八区）→ 自定义区间；
      · 二者均留空 → 不按日历截断，使用全库时间上下界汇总全部记录。
    - 兼容旧链接：未带 range_query 但 URL 上同时有 start_date、end_date → 仍按自定义解析。
    返回: start_utc, end_utc, period_label, period, start_date, end_date
    """
    range_query = request.args.get("range_query") == "1"
    sd = request.args.get("start_date", "").strip()
    ed = request.args.get("end_date", "").strip()

    if range_query:
        if sd and ed:
            try:
                su, eu, lab = parse_custom_range_bounds_utc(sd, ed)
                return {
                    "start_utc": su,
                    "end_utc": eu,
                    "period_label": lab,
                    "period": "custom",
                    "start_date": sd,
                    "end_date": ed,
                }
            except ValueError as ex:
                flash(str(ex), "error")
        elif not sd and not ed:
            return {
                "start_utc": ALL_HISTORY_START_UTC,
                "end_utc": ALL_HISTORY_END_UTC,
                "period_label": "全部时间（起止日期留空）",
                "period": "all",
                "start_date": "",
                "end_date": "",
            }
        else:
            flash(
                "须同时填写开始与结束日期，或二者均留空以汇总全部记录",
                "error",
            )

    if sd and ed:
        try:
            su, eu, lab = parse_custom_range_bounds_utc(sd, ed)
            return {
                "start_utc": su,
                "end_utc": eu,
                "period_label": lab,
                "period": "custom",
                "start_date": sd,
                "end_date": ed,
            }
        except ValueError as ex:
            flash(str(ex), "error")

    period = (request.args.get("period") or "day").lower()
    if period not in ("day", "week", "month"):
        period = "day"
    su, eu, lab = period_bounds_utc(period)
    return {
        "start_utc": su,
        "end_utc": eu,
        "period_label": lab,
        "period": period,
        "start_date": "",
        "end_date": "",
    }
