"""Pure analytics calculations over cleaned, analytics-eligible usage records."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from statistics import mean

from app.schemas.analytics import (
    AnalyticsKpis,
    AnalyticsResult,
    ServiceBreakdownRow,
    TimeSeriesPoint,
)
from app.schemas.data_quality import CleanedUsageRecord


def _eligible_records(records: Sequence[CleanedUsageRecord]) -> list[CleanedUsageRecord]:
    return [record for record in records if record.is_analytics_valid]


def _error_rate_percent(records: Sequence[CleanedUsageRecord]) -> float | None:
    total_requests = sum(record.requests for record in records)
    if total_requests == 0:
        return None
    total_errors = sum(record.errors for record in records)
    return total_errors / total_requests * 100


def filter_records(
    cleaned_records: Sequence[CleanedUsageRecord],
    service: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[CleanedUsageRecord]:
    """Filter eligible cleaned records; both date bounds are inclusive."""
    return [
        record
        for record in _eligible_records(cleaned_records)
        if (service is None or record.service == service)
        and (start_date is None or record.date >= start_date)
        and (end_date is None or record.date <= end_date)
    ]


def calculate_kpis(records: Sequence[CleanedUsageRecord]) -> AnalyticsKpis:
    """Calculate weighted request/error KPIs and sum only valid costs."""
    eligible = _eligible_records(records)
    return AnalyticsKpis(
        total_requests=sum(record.requests for record in eligible),
        error_rate_percent=_error_rate_percent(eligible),
        total_cost_usd=sum(record.cost_usd for record in eligible if record.is_cost_valid),
    )


def build_service_breakdown(
    records: Sequence[CleanedUsageRecord],
) -> list[ServiceBreakdownRow]:
    """Summarize each present service, averaging its available daily p95 values."""
    grouped: dict[str, list[CleanedUsageRecord]] = defaultdict(list)
    for record in _eligible_records(records):
        grouped[record.service].append(record)

    rows = []
    for service, service_records in sorted(grouped.items()):
        available_daily_p95 = [
            record.p95_ms for record in service_records if record.p95_ms is not None
        ]
        rows.append(
            ServiceBreakdownRow(
                service=service,
                total_requests=sum(record.requests for record in service_records),
                error_rate_percent=_error_rate_percent(service_records),
                avg_daily_p95_ms=(mean(available_daily_p95) if available_daily_p95 else None),
                total_cost_usd=sum(
                    record.cost_usd for record in service_records if record.is_cost_valid
                ),
                days_with_data=len({record.date for record in service_records}),
            )
        )
    return rows


def build_time_series(
    records: Sequence[CleanedUsageRecord],
) -> list[TimeSeriesPoint]:
    """Build daily totals; p95_ms is the mean of available service p95 values."""
    grouped: dict[date, list[CleanedUsageRecord]] = defaultdict(list)
    for record in _eligible_records(records):
        grouped[record.date].append(record)

    points = []
    for record_date, daily_records in sorted(grouped.items()):
        available_service_p95 = [
            record.p95_ms for record in daily_records if record.p95_ms is not None
        ]
        points.append(
            TimeSeriesPoint(
                date=record_date,
                requests=sum(record.requests for record in daily_records),
                error_rate_percent=_error_rate_percent(daily_records),
                p95_ms=mean(available_service_p95) if available_service_p95 else None,
            )
        )
    return points


def calculate_analytics(
    cleaned_records: Sequence[CleanedUsageRecord],
    service: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> AnalyticsResult:
    """Return KPIs, service breakdown, and daily series from the same filtered records."""
    filtered = filter_records(cleaned_records, service, start_date, end_date)
    return AnalyticsResult(
        kpis=calculate_kpis(filtered),
        breakdown=build_service_breakdown(filtered),
        time_series=build_time_series(filtered),
    )
