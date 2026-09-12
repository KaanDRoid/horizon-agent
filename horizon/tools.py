from datetime import datetime
from typing import Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field, model_validator

from horizon.config import Settings
from horizon.data import ASSETS
from horizon.rag import Retriever

Asset = Literal["solar-01", "wind-01", "battery-01"]


class Window(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset: Asset
    start: datetime
    end: datetime

    @model_validator(mode="after")
    def check_window(self):
        # API requires naive UTC to avoid accidental local timezone conversion.
        if self.start.tzinfo or self.end.tzinfo:
            raise ValueError("Use UTC timestamps without timezone suffix, e.g. 2026-08-18T00:00:00")
        hours = (self.end - self.start).total_seconds() / 3600
        if not 0 < hours <= 24 * 93:
            raise ValueError("Window must be positive and at most 93 days")
        if any((t.minute, t.second, t.microsecond) != (0, 0, 0) for t in (self.start, self.end)):
            raise ValueError("Hourly data requires hour-aligned window boundaries")
        return self


class AlarmArgs(Window):
    severity: Literal["all", "high", "medium", "low"] = "all"


class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset: Asset
    query: str = Field(min_length=1, max_length=1000)


SCHEMAS = {
    "query_timeseries": Window,
    "get_alarms": AlarmArgs,
    "get_forecast": Window,
    "search_docs": SearchArgs,
}
DESCRIPTIONS = {
    "query_timeseries": "Calculate observed energy, expected energy, availability and coverage in a UTC window.",
    "get_alarms": "Read alarms overlapping a UTC window, optionally filtered by severity. Not just alarms opened in it.",
    "get_forecast": "Compare historical day-ahead forecasts and actuals on matching UTC intervals; reports MAE and bias.",
    "search_docs": "Retrieve synthetic technical guides and logbooks with stable source IDs for the selected asset.",
}
ROLE_TOOLS = {
    "om": ["query_timeseries", "get_alarms", "search_docs"],
    "asset": ["query_timeseries", "get_alarms", "search_docs"],
    "analyst": ["query_timeseries", "get_forecast", "search_docs"],
}


def tool_specs(role: str) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": DESCRIPTIONS[name],
                "parameters": SCHEMAS[name].model_json_schema(),
            },
        }
        for name in ROLE_TOOLS[role]
    ]


class ToolService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.retriever = Retriever(settings)

    def execute(self, role: str, name: str, arguments: dict, scope: Window) -> dict:
        if name not in ROLE_TOOLS[role]:
            raise ValueError(f"Tool {name!r} is not allowed for specialist {role}")
        args = SCHEMAS[name].model_validate(arguments)
        if args.asset != scope.asset:
            raise ValueError("Tool asset differs from request scope")
        if isinstance(args, Window) and (args.start != scope.start or args.end != scope.end):
            raise ValueError("Tool window differs from request scope")
        if name == "search_docs":
            return self.retriever.search(args.query, args.asset)
        with duckdb.connect(str(self.settings.database), read_only=True) as db:
            params = [args.asset, args.start, args.end]
            if name == "query_timeseries":
                row = db.execute(
                    "SELECT count(*), sum(power_mw), sum(expected_mw), avg(available_fraction), "
                    "sum(greatest(power_mw, 0)), sum(greatest(-power_mw, 0)) "
                    "FROM telemetry WHERE asset=? AND ts>=? AND ts<?",
                    params,
                ).fetchone()
                expected_hours = int((args.end - args.start).total_seconds() / 3600)
                battery = args.asset == "battery-01"
                return {
                    "source_id": f"telemetry:{args.asset}:{args.start.isoformat()}:{args.end.isoformat()}",
                    "observed_hours": row[0],
                    "requested_hours": expected_hours,
                    "coverage": row[0] / expected_hours,
                    "missing_hours": expected_hours - row[0],
                    "energy_mwh": row[1],
                    "expected_energy_mwh": row[2],
                    "availability": row[3],
                    "actual_to_expected": row[1] / row[2] if row[2] and not battery else None,
                    "discharge_mwh": row[4] if battery else None,
                    "charge_mwh": row[5] if battery else None,
                    "net_flow": (
                        "net charging"
                        if row[1] < -1e-9
                        else "net discharging"
                        if row[1] > 1e-9
                        else "balanced"
                    )
                    if battery and row[0]
                    else None,
                    "energy_convention": "net energy = discharge - charge; negative means net charging"
                    if battery
                    else "positive energy means generation",
                    "ratio_not_applicable_reason": "Battery net-energy ratios are intentionally not calculated; null is not evidence of outperformance."
                    if battery
                    else None,
                    "synthetic": True,
                }
            if name == "get_alarms":
                rows = db.execute(
                    "SELECT * FROM alarms WHERE asset=? AND opened<? "
                    "AND (closed IS NULL OR closed>?) AND (?='all' OR severity=?) ORDER BY opened",
                    [args.asset, args.end, args.start, args.severity, args.severity],
                ).fetchall()
                return {
                    "source_id": f"alarms:{args.asset}:{args.start.isoformat()}:{args.end.isoformat()}",
                    "alarms": [
                        dict(
                            zip(
                                ["id", "asset", "code", "severity", "opened", "closed", "description"],
                                [v.isoformat() if isinstance(v, datetime) else v for v in row],
                            )
                        )
                        for row in rows
                    ],
                    "synthetic": True,
                }
            row = db.execute(
                "SELECT count(*), avg(abs(t.power_mw-f.power_mw)), "
                "avg(t.power_mw-f.power_mw), sum(f.power_mw), sum(t.power_mw) "
                "FROM forecasts f JOIN telemetry t ON f.asset=t.asset AND f.ts=t.ts "
                "WHERE f.asset=? AND f.ts>=? AND f.ts<?",
                params,
            ).fetchone()
            total = db.execute(
                "SELECT count(*) FROM forecasts WHERE asset=? AND ts>=? AND ts<?", params
            ).fetchone()[0]
            return {
                "source_id": f"forecast:{args.asset}:{args.start.isoformat()}:{args.end.isoformat()}",
                "matched_hours": row[0],
                "forecast_hours": total,
                "unmatched_hours": total - row[0],
                "mae_mw": row[1],
                "bias_actual_minus_forecast_mw": row[2],
                "forecast_energy_mwh_matched": row[3],
                "actual_energy_mwh_matched": row[4],
                "historical_day_ahead": True,
                "synthetic": True,
            }

    def portfolio(self) -> list[dict]:
        return ASSETS
