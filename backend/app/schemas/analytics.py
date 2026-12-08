from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsKpis(BaseModel):
    model_config = ConfigDict(frozen=True)

    total_requests: int
    error_rate_percent: float | None
    total_cost_usd: float


class ServiceBreakdownRow(BaseModel):
    """Per-service totals; avg_daily_p95_ms averages daily p95 values, not aggregate p95."""

    model_config = ConfigDict(frozen=True)

    service: str
    total_requests: int
    error_rate_percent: float | None
    avg_daily_p95_ms: float | None = Field(
        description="Mean of available daily p95 values for this service; not an aggregate p95."
    )
    total_cost_usd: float
    days_with_data: int
    status: Literal["healthy", "warning", "critical"] = "healthy"


class TimeSeriesPoint(BaseModel):
    """One daily point; p95_ms averages service p95 values, not a true aggregate p95."""

    model_config = ConfigDict(frozen=True)

    date: date
    requests: int
    error_rate_percent: float | None
    p95_ms: float | None = Field(
        description="Mean of available service p95 values for this date; not a true p95."
    )


class AnalyticsResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    kpis: AnalyticsKpis
    breakdown: list[ServiceBreakdownRow]
    time_series: list[TimeSeriesPoint]
