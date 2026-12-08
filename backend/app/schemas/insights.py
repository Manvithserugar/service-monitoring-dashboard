from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.analytics import ServiceBreakdownRow

InsightRule = Literal[
    "sustained_latency_increase",
    "rising_error_rate",
    "request_volume_anomaly",
    "missing_telemetry",
]
InsightSeverity = Literal["warning", "critical"]
ServiceStatus = Literal["healthy", "warning", "critical"]


class OperationalInsight(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    rule: InsightRule
    service: str
    metric: str
    severity: InsightSeverity
    observed_change: str
    baseline_description: str
    current_value: float | str | None
    baseline_value: float | str | None
    window_start: date
    window_end: date
    why_it_matters: str


class ServiceHealthStatus(BaseModel):
    model_config = ConfigDict(frozen=True)

    service: str
    status: ServiceStatus


class InsightsResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    insights: list[OperationalInsight]
    service_statuses: list[ServiceHealthStatus]
    service_breakdown: list[ServiceBreakdownRow]
