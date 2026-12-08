"""Deterministic operational insights over filtered, analytics-eligible records."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean, median

from app.schemas.data_quality import CleanedUsageRecord, DataQualityReport
from app.schemas.insights import (
    InsightSeverity,
    InsightsResult,
    OperationalInsight,
    ServiceHealthStatus,
    ServiceStatus,
)
from app.services.analytics import build_service_breakdown, filter_records


@dataclass(frozen=True)
class InsightThresholds:
    recent_window_days: int = 5  # Compare the latest five service dates with data.
    baseline_window_days: int = 14  # Use the fourteen service dates before the recent window.
    minimum_recent_days: int = 5  # Require a complete five-date recent comparison window.
    minimum_baseline_days: int = 14  # Require fourteen earlier service dates for comparisons.
    latency_increase_ratio: float = 1.5  # Warn when recent mean p95 reaches 1.5 times baseline.
    latency_critical_ratio: float = 3.0  # Mark latency critical at three times baseline.
    latency_min_days_above_baseline: int = 4  # Require four recent p95 days above baseline mean.
    error_increase_ratio: float = (
        1.5  # Warn when weighted recent error rate reaches 1.5 times baseline.
    )
    error_critical_ratio: float = 3.0  # Mark error rate critical at three times baseline.
    error_min_increase_percentage_points: float = 0.1  # Ignore smaller absolute rate changes.
    error_min_recent_requests: int = 1000  # Avoid percentage alerts from tiny recent samples.
    request_anomaly_fraction: float = (
        0.5  # Flag daily volume at least 50 percent from baseline median.
    )


DEFAULT_THRESHOLDS = InsightThresholds()


def _weighted_error_rate(records: Sequence[CleanedUsageRecord]) -> float | None:
    requests = sum(record.requests for record in records)
    if requests == 0:
        return None
    return sum(record.errors for record in records) / requests * 100


def _meets_ratio(current: float, baseline: float, ratio: float) -> bool:
    if baseline == 0:
        return current > 0
    return current >= baseline * ratio


def _format_number(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _date_label(value: date) -> str:
    return f"{value.strftime('%b')} {value.day}"


def _date_range_label(start: date, end: date) -> str:
    if start == end:
        return _date_label(start)
    return f"{_date_label(start)}–{_date_label(end)}"


def _comparison_windows(
    service_records: Sequence[CleanedUsageRecord], thresholds: InsightThresholds
) -> tuple[list[date], list[date]] | None:
    service_days = sorted({record.date for record in service_records})
    recent_start = len(service_days) - thresholds.recent_window_days
    baseline_start = recent_start - thresholds.baseline_window_days
    recent_days = service_days[recent_start:]
    baseline_days = service_days[max(0, baseline_start) : recent_start]
    if (
        len(recent_days) < thresholds.minimum_recent_days
        or len(baseline_days) < thresholds.minimum_baseline_days
    ):
        return None
    return baseline_days, recent_days


def _window_records(
    service_records: Sequence[CleanedUsageRecord], days: Sequence[date]
) -> list[CleanedUsageRecord]:
    selected_days = set(days)
    return [record for record in service_records if record.date in selected_days]


def _comparison_description(kind: str, days: Sequence[date]) -> str:
    return f"{kind} of {len(days)} prior service days ({_date_range_label(days[0], days[-1])})"


def _latency_insight(
    service: str,
    baseline_days: Sequence[date],
    recent_days: Sequence[date],
    baseline_records: Sequence[CleanedUsageRecord],
    recent_records: Sequence[CleanedUsageRecord],
    thresholds: InsightThresholds,
) -> OperationalInsight | None:
    baseline_values = [record.p95_ms for record in baseline_records if record.p95_ms is not None]
    recent_values = [record.p95_ms for record in recent_records if record.p95_ms is not None]
    if not baseline_values or not recent_values:
        return None

    baseline_mean = mean(baseline_values)
    recent_mean = mean(recent_values)
    days_above = sum(value > baseline_mean for value in recent_values)
    if not _meets_ratio(recent_mean, baseline_mean, thresholds.latency_increase_ratio):
        return None
    if days_above < thresholds.latency_min_days_above_baseline:
        return None

    severity: InsightSeverity = (
        "critical"
        if _meets_ratio(recent_mean, baseline_mean, thresholds.latency_critical_ratio)
        else "warning"
    )
    return OperationalInsight(
        id=f"sustained_latency_increase:{service}:{recent_days[0].isoformat()}",
        rule="sustained_latency_increase",
        service=service,
        metric="p95_ms",
        severity=severity,
        observed_change=(
            f"recent mean p95 rose from {_format_number(baseline_mean)} ms to "
            f"{_format_number(recent_mean)} ms; {days_above}/{len(recent_days)} recent days "
            "were above the baseline mean"
        ),
        baseline_description=_comparison_description("mean p95", baseline_days),
        current_value=recent_mean,
        baseline_value=baseline_mean,
        window_start=recent_days[0],
        window_end=recent_days[-1],
        why_it_matters="Sustained latency growth can make the service slower for its users.",
    )


def _error_rate_insight(
    service: str,
    baseline_days: Sequence[date],
    recent_days: Sequence[date],
    baseline_records: Sequence[CleanedUsageRecord],
    recent_records: Sequence[CleanedUsageRecord],
    thresholds: InsightThresholds,
) -> OperationalInsight | None:
    baseline_rate = _weighted_error_rate(baseline_records)
    recent_rate = _weighted_error_rate(recent_records)
    recent_requests = sum(record.requests for record in recent_records)
    if baseline_rate is None or recent_rate is None:
        return None
    if recent_requests < thresholds.error_min_recent_requests:
        return None
    if recent_rate - baseline_rate < thresholds.error_min_increase_percentage_points:
        return None
    if not _meets_ratio(recent_rate, baseline_rate, thresholds.error_increase_ratio):
        return None

    severity: InsightSeverity = (
        "critical"
        if _meets_ratio(recent_rate, baseline_rate, thresholds.error_critical_ratio)
        else "warning"
    )
    return OperationalInsight(
        id=f"rising_error_rate:{service}:{recent_days[0].isoformat()}",
        rule="rising_error_rate",
        service=service,
        metric="error_rate_percent",
        severity=severity,
        observed_change=(
            f"weighted error rate rose from {_format_number(baseline_rate)}% to "
            f"{_format_number(recent_rate)}%"
        ),
        baseline_description=_comparison_description("weighted error rate", baseline_days),
        current_value=recent_rate,
        baseline_value=baseline_rate,
        window_start=recent_days[0],
        window_end=recent_days[-1],
        why_it_matters="A rising error rate means a larger share of requests are failing.",
    )


def _consecutive_groups(
    flags: list[tuple[date, int, str]],
) -> list[list[tuple[date, int, str]]]:
    groups: list[list[tuple[date, int, str]]] = []
    for flag in flags:
        if (
            groups
            and groups[-1][-1][2] == flag[2]
            and flag[0] - groups[-1][-1][0] == timedelta(days=1)
        ):
            groups[-1].append(flag)
        else:
            groups.append([flag])
    return groups


def _request_volume_insights(
    service: str,
    baseline_days: Sequence[date],
    recent_days: Sequence[date],
    service_records: Sequence[CleanedUsageRecord],
    thresholds: InsightThresholds,
) -> list[OperationalInsight]:
    baseline_records = _window_records(service_records, baseline_days)
    daily_requests = {
        day: sum(record.requests for record in service_records if record.date == day)
        for day in recent_days
    }
    baseline_daily_requests = [
        sum(record.requests for record in baseline_records if record.date == day)
        for day in baseline_days
    ]
    baseline_median = float(median(baseline_daily_requests))

    flags: list[tuple[date, int, str]] = []
    for day in recent_days:
        requests = daily_requests[day]
        if baseline_median == 0:
            direction = "spike" if requests > 0 else ""
        elif requests >= baseline_median * (1 + thresholds.request_anomaly_fraction):
            direction = "spike"
        elif requests <= baseline_median * (1 - thresholds.request_anomaly_fraction):
            direction = "drop"
        else:
            direction = ""
        if direction:
            flags.append((day, requests, direction))

    insights = []
    baseline_description = (
        f"median daily requests across {len(baseline_days)} baseline service days "
        f"({_date_range_label(baseline_days[0], baseline_days[-1])})"
    )
    for group in _consecutive_groups(flags):
        direction = group[0][2]
        values = [item[1] for item in group]
        average = mean(values)
        if baseline_median == 0:
            change_detail = "above a zero-request baseline"
        else:
            change_fraction = abs(average - baseline_median) / baseline_median * 100
            side = "above" if direction == "spike" else "below"
            change_detail = f"{_format_number(change_fraction)}% {side} the baseline median"
        label = _date_range_label(group[0][0], group[-1][0])
        insights.append(
            OperationalInsight(
                id=f"request_volume_anomaly:{service}:{direction}:{group[0][0].isoformat()}",
                rule="request_volume_anomaly",
                service=service,
                metric="requests",
                severity="warning",
                observed_change=(
                    f"request volume {direction} on {label}: mean {_format_number(average)} "
                    f"requests/day vs baseline median {_format_number(baseline_median)} "
                    f"({change_detail})"
                ),
                baseline_description=baseline_description,
                current_value=average,
                baseline_value=baseline_median,
                window_start=group[0][0],
                window_end=group[-1][0],
                why_it_matters=(
                    "An unusual volume change can indicate demand shifts or a service problem."
                ),
            )
        )
    return insights


def _missing_telemetry_insights(
    records: Sequence[CleanedUsageRecord],
    quality_report: DataQualityReport,
    service: str | None,
    start_date: date | None,
    end_date: date | None,
) -> tuple[list[OperationalInsight], dict[str, list[date]]]:
    null_dates: dict[str, list[date]] = defaultdict(list)
    for record in records:
        if record.p95_ms is None:
            null_dates[record.service].append(record.date)

    missing_dates: dict[str, list[date]] = defaultdict(list)
    for missing in quality_report.missing_combinations:
        missing_date = date.fromisoformat(missing.date)
        if service is not None and missing.service != service:
            continue
        if start_date is not None and missing_date < start_date:
            continue
        if end_date is not None and missing_date > end_date:
            continue
        missing_dates[missing.service].append(missing_date)

    insights = []
    affected_services = sorted(set(null_dates) | set(missing_dates))
    for affected_service in affected_services:
        null_days = sorted(set(null_dates.get(affected_service, [])))
        missing_days = sorted(set(missing_dates.get(affected_service, [])))
        observed_parts = []
        if null_days:
            observed_parts.append("null p95 on " + ", ".join(_date_label(day) for day in null_days))
        if missing_days:
            observed_parts.append(
                "missing record on " + ", ".join(_date_label(day) for day in missing_days)
            )
        affected_dates = sorted(set(null_days) | set(missing_days))
        insights.append(
            OperationalInsight(
                id=f"missing_telemetry:{affected_service}:{affected_dates[0].isoformat()}",
                rule="missing_telemetry",
                service=affected_service,
                metric="telemetry",
                severity="warning",
                observed_change="; ".join(observed_parts),
                baseline_description="filtered cleaned records and data-quality report",
                current_value=(
                    f"{len(null_days)} null p95 day(s); "
                    f"{len(missing_days)} missing service/date combination(s)"
                ),
                baseline_value=None,
                window_start=affected_dates[0],
                window_end=affected_dates[-1],
                why_it_matters=(
                    "Missing telemetry can hide service degradation and weaken comparisons."
                ),
            )
        )
    return insights, {key: sorted(set(value)) for key, value in missing_dates.items()}


def _service_status(insights: Sequence[OperationalInsight]) -> ServiceStatus:
    if any(insight.severity == "critical" for insight in insights):
        return "critical"
    if insights:
        return "warning"
    return "healthy"


def generate_insights(
    cleaned_records: Sequence[CleanedUsageRecord],
    quality_report: DataQualityReport,
    service: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    thresholds: InsightThresholds = DEFAULT_THRESHOLDS,
) -> InsightsResult:
    """Return filtered insights, per-service health, and health-enriched breakdown rows."""
    filtered = filter_records(cleaned_records, service, start_date, end_date)
    records_by_service: dict[str, list[CleanedUsageRecord]] = defaultdict(list)
    for record in filtered:
        records_by_service[record.service].append(record)

    insights: list[OperationalInsight] = []
    for service_name, service_records in sorted(records_by_service.items()):
        windows = _comparison_windows(service_records, thresholds)
        if windows is None:
            continue
        baseline_days, recent_days = windows
        baseline_records = _window_records(service_records, baseline_days)
        recent_records = _window_records(service_records, recent_days)
        latency = _latency_insight(
            service_name,
            baseline_days,
            recent_days,
            baseline_records,
            recent_records,
            thresholds,
        )
        if latency is not None:
            insights.append(latency)
        error_rate = _error_rate_insight(
            service_name,
            baseline_days,
            recent_days,
            baseline_records,
            recent_records,
            thresholds,
        )
        if error_rate is not None:
            insights.append(error_rate)
        insights.extend(
            _request_volume_insights(
                service_name,
                baseline_days,
                recent_days,
                service_records,
                thresholds,
            )
        )

    telemetry_insights, missing_by_service = _missing_telemetry_insights(
        filtered, quality_report, service, start_date, end_date
    )
    insights.extend(telemetry_insights)
    insights.sort(key=lambda insight: (insight.severity != "critical", insight.service))

    service_names = sorted(set(records_by_service) | set(missing_by_service))
    statuses = []
    status_by_service: dict[str, ServiceStatus] = {}
    for service_name in service_names:
        status = _service_status(
            [insight for insight in insights if insight.service == service_name]
        )
        status_by_service[service_name] = status
        statuses.append(ServiceHealthStatus(service=service_name, status=status))

    status_breakdown = [
        row.model_copy(update={"status": status_by_service[row.service]})
        for row in build_service_breakdown(filtered)
    ]
    return InsightsResult(
        insights=insights,
        service_statuses=statuses,
        service_breakdown=status_breakdown,
    )
