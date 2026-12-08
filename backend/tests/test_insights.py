import json
from datetime import date
from pathlib import Path

import pytest

from app.schemas.data_quality import CleanedUsageRecord, DataQualityReport, MissingCombination
from app.services.data_quality import run_data_quality_pipeline
from app.services.insights import generate_insights

DATASET_PATH = Path(__file__).parents[1] / "data" / "service-usage.json"


def cleaned_record(
    *,
    day: int,
    service: str = "auth-api",
    requests: int = 1000,
    errors: int = 10,
    p95_ms: float | None = 100.0,
    is_analytics_valid: bool = True,
) -> CleanedUsageRecord:
    return CleanedUsageRecord(
        source_index=day,
        date=date(2026, 10, day),
        service=service,
        region="ap-south-1",
        requests=requests,
        errors=errors,
        p95_ms=p95_ms,
        cost_usd=10.0,
        is_cost_valid=True,
        is_analytics_valid=is_analytics_valid,
    )


def quality_report(*missing: tuple[str, int]) -> DataQualityReport:
    missing_rows = [
        MissingCombination(service=service, date=f"2026-10-{day:02d}") for service, day in missing
    ]
    return DataQualityReport(
        raw_record_count=0,
        cleaned_record_count=0,
        rejected_record_count=0,
        issue_counts={},
        issues=[],
        corrections=[],
        missing_combinations=missing_rows,
    )


def daily_series(
    service: str = "auth-api",
    *,
    recent_p95: dict[int, float | None] | None = None,
    recent_errors: dict[int, int] | None = None,
    recent_requests: dict[int, int] | None = None,
    baseline_p95: dict[int, float | None] | None = None,
    baseline_errors: dict[int, int] | None = None,
    baseline_requests: dict[int, int] | None = None,
) -> list[CleanedUsageRecord]:
    recent_p95 = recent_p95 or {}
    recent_errors = recent_errors or {}
    recent_requests = recent_requests or {}
    baseline_p95 = baseline_p95 or {}
    baseline_errors = baseline_errors or {}
    baseline_requests = baseline_requests or {}
    records = []
    for day in range(1, 20):
        if day <= 14:
            records.append(
                cleaned_record(
                    day=day,
                    service=service,
                    requests=baseline_requests.get(day, 1000),
                    errors=baseline_errors.get(day, 10),
                    p95_ms=baseline_p95.get(day, 100.0),
                )
            )
        else:
            records.append(
                cleaned_record(
                    day=day,
                    service=service,
                    requests=recent_requests.get(day, 1000),
                    errors=recent_errors.get(day, 10),
                    p95_ms=recent_p95.get(day, 100.0),
                )
            )
    return records


def test_sustained_latency_increase_fires_but_single_spike_and_mild_drift_do_not() -> None:
    sustained = daily_series(recent_p95={day: 160.0 for day in range(15, 20)})
    single_spike = daily_series(recent_p95={19: 200.0})
    mild_drift = daily_series(recent_p95={day: 140.0 for day in range(15, 20)})

    sustained_result = generate_insights(sustained, quality_report())

    assert [insight.rule for insight in sustained_result.insights] == ["sustained_latency_increase"]
    assert sustained_result.insights[0].severity == "warning"
    assert not generate_insights(single_spike, quality_report()).insights
    assert not generate_insights(mild_drift, quality_report()).insights


def test_rising_weighted_error_rate_fires_and_tiny_percentage_rise_does_not() -> None:
    rising = daily_series(recent_errors={day: 20 for day in range(15, 20)})
    tiny = daily_series(
        baseline_requests={day: 100_000 for day in range(1, 15)},
        baseline_errors={day: 10 for day in range(1, 15)},
        recent_requests={day: 100_000 for day in range(15, 20)},
        recent_errors={day: 30 for day in range(15, 20)},
    )

    result = generate_insights(rising, quality_report())

    error_insight = next(item for item in result.insights if item.rule == "rising_error_rate")
    assert error_insight.baseline_value == 1.0
    assert error_insight.current_value == 2.0
    assert error_insight.severity == "warning"
    assert not generate_insights(tiny, quality_report()).insights


def test_volume_spikes_and_drops_group_consecutive_days_by_direction() -> None:
    records = daily_series(
        recent_requests={15: 1600, 16: 1700, 17: 1000, 18: 400, 19: 300},
        recent_errors={day: 0 for day in range(15, 20)},
        baseline_errors={day: 0 for day in range(1, 15)},
    )

    result = generate_insights(records, quality_report())

    volume = [item for item in result.insights if item.rule == "request_volume_anomaly"]
    assert len(volume) == 2
    assert "spike on Oct 15–Oct 16" in volume[0].observed_change
    assert "drop on Oct 18–Oct 19" in volume[1].observed_change
    assert all(item.severity == "warning" for item in volume)


def test_normal_day_to_day_fluctuation_does_not_trigger_insights() -> None:
    records = daily_series(recent_requests={15: 1200, 16: 800, 17: 1100, 18: 900, 19: 1000})

    assert generate_insights(records, quality_report()).insights == []


def test_missing_telemetry_reports_null_latency_and_missing_dates() -> None:
    records = daily_series(baseline_p95={2: None})

    result = generate_insights(records, quality_report(("auth-api", 10)))

    missing = next(item for item in result.insights if item.rule == "missing_telemetry")
    assert "null p95 on Oct 2" in missing.observed_change
    assert "missing record on Oct 10" in missing.observed_change
    assert missing.severity == "warning"
    assert result.service_statuses[0].status == "warning"


def test_insufficient_history_skips_comparison_rules_without_crashing() -> None:
    records = [
        cleaned_record(day=day, p95_ms=300.0 if day > 5 else 100.0, errors=100)
        for day in range(1, 11)
    ]

    result = generate_insights(records, quality_report())

    assert result.insights == []
    assert result.service_statuses[0].status == "healthy"


def test_null_latency_is_skipped_inside_comparison_windows() -> None:
    baseline_nulls = {day: None for day in range(1, 5)}
    recent_with_null = {day: 200.0 for day in range(15, 19)} | {19: None}
    records = daily_series(baseline_p95=baseline_nulls, recent_p95=recent_with_null)

    result = generate_insights(records, quality_report())

    latency = next(item for item in result.insights if item.rule == "sustained_latency_increase")
    assert latency.baseline_value == 100.0
    assert latency.current_value == 200.0
    assert "4/5 recent days" in latency.observed_change


def test_statuses_and_breakdown_status_follow_insight_severity_and_filters() -> None:
    records = []
    records.extend(daily_series("critical-api", recent_p95={day: 400.0 for day in range(15, 20)}))
    records.extend(daily_series("warning-api", recent_p95={day: 160.0 for day in range(15, 20)}))
    records.extend(daily_series("healthy-api"))
    records.extend(daily_series("excluded-api", recent_p95={day: 900.0 for day in range(15, 20)}))
    records = [
        record.model_copy(update={"is_analytics_valid": False})
        if record.service == "excluded-api"
        else record
        for record in records
    ]

    all_services = generate_insights(records, quality_report())
    filtered = generate_insights(
        records,
        quality_report(("warning-api", 19), ("critical-api", 18)),
        service="healthy-api",
        start_date=date(2026, 10, 18),
        end_date=date(2026, 10, 19),
    )
    statuses = {item.service: item.status for item in all_services.service_statuses}
    breakdown_statuses = {row.service: row.status for row in all_services.service_breakdown}

    assert statuses == {
        "critical-api": "critical",
        "healthy-api": "healthy",
        "warning-api": "warning",
    }
    assert breakdown_statuses == statuses
    assert [item.service for item in filtered.service_statuses] == ["healthy-api"]
    assert filtered.insights == []
    assert [row.service for row in filtered.service_breakdown] == ["healthy-api"]


def test_service_and_date_filters_also_limit_missing_telemetry() -> None:
    records = daily_series("auth-api") + daily_series(
        "ledger", recent_p95={day: 400.0 for day in range(15, 20)}
    )

    result = generate_insights(
        records,
        quality_report(("auth-api", 2), ("auth-api", 18), ("ledger", 19)),
        service="auth-api",
        start_date=date(2026, 10, 18),
        end_date=date(2026, 10, 19),
    )

    assert len(result.insights) == 1
    assert result.insights[0].rule == "missing_telemetry"
    assert result.insights[0].observed_change == "missing record on Oct 18"
    assert [(status.service, status.status) for status in result.service_statuses] == [
        ("auth-api", "warning")
    ]


def test_real_dataset_search_latency_and_error_insights_match_window_values() -> None:
    raw_records = json.loads(DATASET_PATH.read_text())
    pipeline = run_data_quality_pipeline(raw_records)
    result = generate_insights(pipeline.records, pipeline.report, service="search")

    search_insights = {item.rule: item for item in result.insights}
    latency = search_insights["sustained_latency_increase"]
    errors = search_insights["rising_error_rate"]
    assert latency.window_start == date(2026, 10, 26)
    assert latency.window_end == date(2026, 10, 30)
    assert latency.baseline_value == pytest.approx(360.7857142857)
    assert latency.current_value == pytest.approx(1186.6)
    assert errors.baseline_value == pytest.approx(0.8164785164)
    assert errors.current_value == pytest.approx(2.9459536249)

    search_records = [record for record in pipeline.records if record.service == "search"]
    daily_p95 = {record.date: record.p95_ms for record in search_records}
    assert daily_p95[date(2026, 10, 21)] == 335.0
    assert daily_p95[date(2026, 10, 30)] == 1389.0
