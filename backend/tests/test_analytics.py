import json
from datetime import date
from pathlib import Path

import pytest

from app.schemas.data_quality import CleanedUsageRecord
from app.services.analytics import (
    build_service_breakdown,
    build_time_series,
    calculate_analytics,
    calculate_kpis,
)
from app.services.data_quality import run_data_quality_pipeline

DATASET_PATH = Path(__file__).parents[1] / "data" / "service-usage.json"


def cleaned_record(
    *,
    day: int = 1,
    service: str = "auth-api",
    requests: int = 100,
    errors: int = 2,
    p95_ms: float | None = 50.0,
    cost_usd: float = 10.0,
    is_cost_valid: bool = True,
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
        cost_usd=cost_usd,
        is_cost_valid=is_cost_valid,
        is_analytics_valid=is_analytics_valid,
    )


def test_kpis_use_weighted_error_rate_and_keep_invalid_cost_requests() -> None:
    records = [
        cleaned_record(day=1, requests=100, errors=10, cost_usd=10.0),
        cleaned_record(day=2, requests=900, errors=9, cost_usd=20.0),
        cleaned_record(
            day=2,
            requests=50,
            errors=1,
            cost_usd=-5.0,
            is_cost_valid=False,
        ),
    ]

    result = calculate_kpis(records)

    expected_weighted_rate = 20 / 1050 * 100
    average_of_daily_rates = ((10 / 100 * 100) + (10 / 950 * 100)) / 2
    assert result.total_requests == 1050
    assert result.error_rate_percent == pytest.approx(expected_weighted_rate)
    assert result.error_rate_percent != pytest.approx(average_of_daily_rates)
    assert result.total_cost_usd == pytest.approx(30.0)


def test_breakdown_averages_non_null_daily_p95_values() -> None:
    records = [
        cleaned_record(day=1, p95_ms=100.0),
        cleaned_record(day=2, p95_ms=None),
        cleaned_record(day=3, p95_ms=300.0),
    ]

    row = build_service_breakdown(records)[0]

    assert row.avg_daily_p95_ms == pytest.approx((100 + 300) / 2)
    assert row.days_with_data == 3


def test_all_null_p95_values_produce_null_averages() -> None:
    records = [
        cleaned_record(day=1, p95_ms=None),
        cleaned_record(day=2, p95_ms=None),
    ]

    assert build_service_breakdown(records)[0].avg_daily_p95_ms is None
    assert all(point.p95_ms is None for point in build_time_series(records))


def test_service_and_inclusive_date_filters_apply_to_all_sections() -> None:
    records = [
        cleaned_record(day=1, service="auth-api", requests=10),
        cleaned_record(day=2, service="auth-api", requests=20),
        cleaned_record(day=3, service="auth-api", requests=30),
        cleaned_record(day=2, service="ledger", requests=200),
        cleaned_record(day=2, service="auth-api", requests=999, is_analytics_valid=False),
    ]

    result = calculate_analytics(
        records,
        service="auth-api",
        start_date=date(2026, 10, 2),
        end_date=date(2026, 10, 3),
    )

    assert result.kpis.total_requests == 50
    assert [row.service for row in result.breakdown] == ["auth-api"]
    assert result.breakdown[0].total_requests == 50
    assert [point.date for point in result.time_series] == [
        date(2026, 10, 2),
        date(2026, 10, 3),
    ]
    assert [point.requests for point in result.time_series] == [20, 30]


def test_empty_data_and_no_match_have_empty_results_and_null_rates() -> None:
    empty = calculate_analytics([])
    no_match = calculate_analytics([cleaned_record()], service="ledger")

    for result in (empty, no_match):
        assert result.kpis.total_requests == 0
        assert result.kpis.error_rate_percent is None
        assert result.kpis.total_cost_usd == 0
        assert result.breakdown == []
        assert result.time_series == []


def test_zero_request_rates_are_null_in_kpis_breakdown_and_time_series() -> None:
    records = [
        cleaned_record(day=1, service="auth-api", requests=0, errors=0, p95_ms=100.0),
        cleaned_record(day=1, service="ledger", requests=0, errors=0, p95_ms=None),
    ]

    result = calculate_analytics(records)

    assert result.kpis.error_rate_percent is None
    assert all(row.error_rate_percent is None for row in result.breakdown)
    assert result.time_series[0].error_rate_percent is None
    assert result.time_series[0].p95_ms == pytest.approx(100.0)


def test_kpis_equal_sum_of_breakdown_totals() -> None:
    records = [
        cleaned_record(day=1, service="auth-api", requests=100, errors=2, cost_usd=12.0),
        cleaned_record(day=1, service="ledger", requests=300, errors=6, cost_usd=18.0),
        cleaned_record(
            day=2,
            service="ledger",
            requests=50,
            errors=1,
            cost_usd=-1.0,
            is_cost_valid=False,
        ),
    ]

    result = calculate_analytics(records)

    assert result.kpis.total_requests == sum(row.total_requests for row in result.breakdown)
    assert result.kpis.total_cost_usd == pytest.approx(
        sum(row.total_cost_usd for row in result.breakdown)
    )
    assert result.kpis.error_rate_percent == pytest.approx(9 / 450 * 100)


def test_real_dataset_kpis_match_independent_sums_and_search_daily_p95() -> None:
    raw_records = json.loads(DATASET_PATH.read_text())
    cleaned_records = run_data_quality_pipeline(raw_records).records
    analytics = calculate_analytics(cleaned_records)
    eligible = [record for record in cleaned_records if record.is_analytics_valid]

    expected_requests = sum(record.requests for record in eligible)
    expected_errors = sum(record.errors for record in eligible)
    expected_cost = sum(record.cost_usd for record in eligible if record.is_cost_valid)
    assert analytics.kpis.total_requests == expected_requests
    assert analytics.kpis.error_rate_percent == pytest.approx(
        expected_errors / expected_requests * 100
    )
    assert analytics.kpis.total_cost_usd == pytest.approx(expected_cost)

    search_series = calculate_analytics(cleaned_records, service="search").time_series
    search_p95 = {point.date: point.p95_ms for point in search_series}
    assert search_p95[date(2026, 10, 21)] == pytest.approx(335.0)
    assert search_p95[date(2026, 10, 30)] == pytest.approx(1389.0)
