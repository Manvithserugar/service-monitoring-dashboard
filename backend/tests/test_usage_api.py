import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_data_quality_result
from app.main import app
from app.schemas.data_quality import DataQualityResult
from app.services.data_quality import EXPECTED_SERVICES, run_data_quality_pipeline

DATASET_PATH = Path(__file__).parents[1] / "data" / "service-usage.json"


@pytest.fixture(scope="module")
def dataset_result() -> DataQualityResult:
    return run_data_quality_pipeline(json.loads(DATASET_PATH.read_text()))


@pytest.fixture
def client(dataset_result: DataQualityResult):
    async def override_data_provider() -> DataQualityResult:
        return dataset_result

    app.dependency_overrides[get_data_quality_result] = override_data_provider
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_data_quality_result, None)


def test_usage_success_returns_full_typed_response_shape(client: TestClient) -> None:
    response = client.get("/api/usage")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "filters",
        "meta",
        "kpis",
        "service_breakdown",
        "time_series",
        "insights",
        "data_quality",
    }
    assert body["filters"] == {"service": None, "start_date": None, "end_date": None}
    assert body["meta"] == {
        "all_services": list(EXPECTED_SERVICES),
        "data_start_date": "2026-10-01",
        "data_end_date": "2026-10-30",
    }
    assert set(body["kpis"]) == {"total_requests", "error_rate_percent", "total_cost_usd"}
    assert set(body["service_breakdown"][0]) == {
        "service",
        "total_requests",
        "error_rate_percent",
        "avg_daily_p95_ms",
        "total_cost_usd",
        "days_with_data",
        "status",
    }
    assert set(body["time_series"][0]) == {
        "date",
        "requests",
        "error_rate_percent",
        "p95_ms",
    }
    assert set(body["insights"][0]) == {
        "id",
        "rule",
        "service",
        "metric",
        "severity",
        "observed_change",
        "baseline_description",
        "current_value",
        "baseline_value",
        "window_start",
        "window_end",
        "why_it_matters",
    }
    assert set(body["data_quality"]) == {
        "raw_record_count",
        "cleaned_record_count",
        "issue_counts",
        "corrections",
        "missing_combinations",
        "issues",
    }
    assert set(body["data_quality"]["corrections"][0]) == {
        "type",
        "source_index",
        "date",
        "original_value",
        "corrected_value",
        "evidence",
        "reason",
    }
    assert "target_service_profile" in body["data_quality"]["corrections"][0]["evidence"]


def test_service_filter_updates_analytics_breakdown_series_and_insights(
    client: TestClient,
) -> None:
    ledger_response = client.get("/api/usage", params={"service": "ledger"})
    search_response = client.get("/api/usage", params={"service": "search"})

    ledger = ledger_response.json()
    search = search_response.json()
    assert ledger_response.status_code == search_response.status_code == 200
    assert ledger["filters"]["service"] == "ledger"
    assert [row["service"] for row in ledger["service_breakdown"]] == ["ledger"]
    assert all(point["requests"] > 0 for point in ledger["time_series"])
    assert not any(insight["service"] == "search" for insight in ledger["insights"])
    assert [row["service"] for row in search["service_breakdown"]] == ["search"]
    assert {insight["rule"] for insight in search["insights"]} >= {
        "sustained_latency_increase",
        "rising_error_rate",
    }
    assert ledger["kpis"] != search["kpis"]
    assert (
        ledger["meta"]["all_services"] == search["meta"]["all_services"] == list(EXPECTED_SERVICES)
    )


def test_date_filter_is_inclusive_on_both_ends(client: TestClient) -> None:
    response = client.get(
        "/api/usage",
        params={
            "service": "search",
            "start_date": "2026-10-21",
            "end_date": "2026-10-21",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["filters"] == {
        "service": "search",
        "start_date": "2026-10-21",
        "end_date": "2026-10-21",
    }
    assert body["kpis"]["total_requests"] == 285654
    assert [point["date"] for point in body["time_series"]] == ["2026-10-21"]
    assert body["time_series"][0]["p95_ms"] == 335.0
    assert body["service_breakdown"][0]["days_with_data"] == 1
    assert body["insights"] == []


@pytest.mark.parametrize(
    ("params", "parameter", "message_fragment"),
    [
        (
            {"start_date": "2026-10-20", "end_date": "2026-10-01"},
            "start_date",
            "on or before",
        ),
        ({"service": "not-a-service"}, "service", "Valid services:"),
        ({"start_date": "not-a-date"}, "start_date", "valid date"),
    ],
)
def test_all_invalid_queries_use_the_documented_422_shape(
    client: TestClient,
    params: dict[str, str],
    parameter: str,
    message_fragment: str,
) -> None:
    response = client.get("/api/usage", params=params)

    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == "invalid_request"
    detail = next(item for item in body["error"]["details"] if item["parameter"] == parameter)
    assert message_fragment in detail["message"]
    if parameter == "service":
        assert all(service in detail["message"] for service in EXPECTED_SERVICES)


def test_valid_empty_result_returns_zero_null_kpis_and_empty_lists(client: TestClient) -> None:
    response = client.get(
        "/api/usage",
        params={"start_date": "2026-11-01", "end_date": "2026-11-30"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["kpis"] == {
        "total_requests": 0,
        "error_rate_percent": None,
        "total_cost_usd": 0.0,
    }
    assert body["service_breakdown"] == []
    assert body["time_series"] == []
    assert body["insights"] == []


@pytest.mark.parametrize(
    ("start_date", "end_date", "available_dates"),
    [
        ("2026-09-29", "2026-10-02", ["2026-10-01", "2026-10-02"]),
        ("2026-10-29", "2026-11-02", ["2026-10-29", "2026-10-30"]),
    ],
)
def test_partly_outside_date_ranges_return_only_available_dates(
    client: TestClient,
    start_date: str,
    end_date: str,
    available_dates: list[str],
) -> None:
    response = client.get(
        "/api/usage",
        params={"start_date": start_date, "end_date": end_date},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["filters"] == {
        "service": None,
        "start_date": start_date,
        "end_date": end_date,
    }
    assert [point["date"] for point in body["time_series"]] == available_dates


def test_response_kpis_equal_breakdown_totals_and_services_always_list_all_eight(
    client: TestClient,
) -> None:
    for params in ({}, {"service": "search"}, {"service": "ledger"}):
        body = client.get("/api/usage", params=params).json()
        assert body["meta"]["all_services"] == list(EXPECTED_SERVICES)
        assert body["kpis"]["total_requests"] == sum(
            row["total_requests"] for row in body["service_breakdown"]
        )


def test_data_quality_summary_is_dataset_wide_and_ignores_filters(client: TestClient) -> None:
    unfiltered = client.get("/api/usage").json()["data_quality"]
    filtered = client.get(
        "/api/usage",
        params={
            "service": "search",
            "start_date": "2026-10-21",
            "end_date": "2026-10-21",
        },
    ).json()["data_quality"]

    assert filtered == unfiltered
    assert unfiltered["raw_record_count"] == 241
    assert unfiltered["cleaned_record_count"] == 240
    assert unfiltered["issue_counts"] == {
        "correction": 1,
        "exact_duplicate": 1,
        "negative_cost": 1,
        "null_latency": 2,
        "service_normalized": 1,
    }


def test_cached_provider_runs_the_loader_once(
    monkeypatch, dataset_result: DataQualityResult
) -> None:
    from app.api import dependencies

    calls = 0

    def load_once() -> DataQualityResult:
        nonlocal calls
        calls += 1
        return dataset_result

    dependencies._get_cached_data_quality_result.cache_clear()
    monkeypatch.setattr(dependencies, "_load_data_quality_result", load_once)

    first = dependencies._get_cached_data_quality_result()
    second = dependencies._get_cached_data_quality_result()

    assert first is second is dataset_result
    assert calls == 1
    dependencies._get_cached_data_quality_result.cache_clear()
