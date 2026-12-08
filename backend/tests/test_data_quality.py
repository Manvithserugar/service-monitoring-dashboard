import json
from copy import deepcopy
from datetime import date
from pathlib import Path

from app.services.data_quality import run_data_quality_pipeline

DATASET_PATH = Path(__file__).parents[1] / "data" / "service-usage.json"


def make_record(
    *,
    day: str = "2026-10-01",
    service: str = "auth-api",
    region: str = "ap-south-1",
    requests: int = 100,
    errors: int = 2,
    p95_ms: int | None = 50,
    cost_usd: float = 10.0,
) -> dict[str, object]:
    return {
        "date": day,
        "service": service,
        "region": region,
        "requests": requests,
        "errors": errors,
        "p95_ms": p95_ms,
        "cost_usd": cost_usd,
    }


def make_mislabel_fixture(*, target_day_already_present: bool = False) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for day, requests, latency, cost in (
        ("2026-10-01", 500_000, 41, 120.0),
        ("2026-10-02", 550_000, 45, 135.0),
        ("2026-10-03", 600_000, 50, 150.0),
    ):
        rows.append(
            make_record(
                day=day,
                service="web-gateway",
                requests=requests,
                p95_ms=latency,
                cost_usd=cost,
            )
        )
        rows.append(
            make_record(
                day=day,
                service="payments-api",
                requests=80_000 + (requests - 500_000) // 10,
                p95_ms=160 + (latency - 41),
                cost_usd=70.0 + (cost - 120.0) / 2,
            )
        )
    if target_day_already_present:
        rows.append(make_record(day="2026-10-19", service="web-gateway", requests=510_000))
    rows.append(make_record(day="2026-10-19", service="payments-api", requests=90_000))
    rows.append(
        make_record(
            day="2026-10-19",
            service="Payments-API",
            requests=550_000,
            p95_ms=45,
            cost_usd=135.0,
        )
    )
    return rows


def test_validation_rejects_invalid_records_and_keeps_out_of_window_dates() -> None:
    missing_field = make_record()
    del missing_field["region"]
    wrong_type = make_record(requests="100")
    rows = [
        make_record(day="2026-11-01"),
        make_record(day="2026-10-32"),
        make_record(requests=-1),
        make_record(errors=-1),
        missing_field,
        wrong_type,
    ]

    result = run_data_quality_pipeline(rows)

    assert [record.date for record in result.records] == [date(2026, 11, 1)]
    assert result.report.rejected_record_count == 5
    assert result.report.issue_counts == {
        "invalid_date": 1,
        "invalid_record": 2,
        "negative_errors": 1,
        "negative_requests": 1,
    }
    assert any("missing required field 'region'" in issue.reason for issue in result.report.issues)
    assert any("requests" in issue.reason for issue in result.report.issues)


def test_quality_flags_preserve_null_latency_invalid_cost_unknown_service_and_error_count() -> None:
    rows = [
        make_record(service=" mystery ", p95_ms=None, cost_usd=-2.5, requests=1, errors=3),
    ]

    result = run_data_quality_pipeline(rows)

    record = result.records[0]
    assert record.service == "mystery"
    assert record.p95_ms is None
    assert record.is_cost_valid is False
    assert record.is_analytics_valid is False
    assert record.requests == 1 and record.errors == 3
    assert result.report.issue_counts == {
        "errors_exceed_requests": 1,
        "negative_cost": 1,
        "null_latency": 1,
        "service_normalized": 1,
        "unknown_service": 1,
    }


def test_exact_duplicates_are_removed_and_conflicting_rows_are_excluded() -> None:
    first = make_record(service="ledger")
    rows = [first, deepcopy(first), make_record(service="ledger", requests=101)]

    result = run_data_quality_pipeline(rows)

    assert len(result.records) == 2
    assert result.report.issue_counts["exact_duplicate"] == 1
    assert result.report.issue_counts["conflicting_duplicate"] == 2
    assert all(not record.is_analytics_valid for record in result.records)
    assert {
        issue.source_index
        for issue in result.report.issues
        if issue.type == "conflicting_duplicate"
    } == {
        1,
        3,
    }


def test_mislabel_is_corrected_with_historical_metric_evidence() -> None:
    rows = make_mislabel_fixture()

    result = run_data_quality_pipeline(rows)

    candidate = next(record for record in result.records if record.source_index == len(rows))
    assert candidate.service == "web-gateway"
    assert len(result.report.corrections) == 1
    correction = result.report.corrections[0]
    assert correction.original_value == "Payments-API"
    assert correction.corrected_value == "web-gateway"
    assert correction.evidence["target_service_missing_on_date"] is True
    assert result.report.issue_counts["correction"] == 1


def test_mislabel_is_flagged_when_target_already_has_a_record() -> None:
    rows = make_mislabel_fixture(target_day_already_present=True)

    result = run_data_quality_pipeline(rows)

    candidate = next(record for record in result.records if record.source_index == len(rows))
    assert candidate.service == "payments-api"
    assert result.report.corrections == []
    issue = next(issue for issue in result.report.issues if issue.type == "suspected_mislabel")
    assert issue.action_taken == "flagged"
    assert "already has a record" in issue.reason


def test_mislabel_is_not_corrected_without_target_metric_evidence() -> None:
    rows = [
        make_record(day="2026-10-01", service="payments-api", requests=80_000, p95_ms=160),
        make_record(day="2026-10-02", service="payments-api", requests=90_000, p95_ms=180),
        make_record(day="2026-10-03", service="payments-api", requests=100_000, p95_ms=200),
        make_record(day="2026-10-19", service="payments-api", requests=90_000, p95_ms=180),
        make_record(
            day="2026-10-19",
            service="Payments-API",
            requests=550_000,
            p95_ms=45,
            cost_usd=135.0,
        ),
    ]

    result = run_data_quality_pipeline(rows)

    candidate = next(record for record in result.records if record.source_index == len(rows))
    assert candidate.service == "payments-api"
    assert result.report.corrections == []
    issue = next(issue for issue in result.report.issues if issue.type == "suspected_mislabel")
    assert issue.action_taken == "flagged"
    assert "insufficient target-service history" in issue.reason


def test_missing_combinations_are_reported_without_fabricating_records() -> None:
    rows = [make_record(day="2026-10-01", service="auth-api")]

    result = run_data_quality_pipeline(rows)

    assert len(result.records) == 1
    assert len(result.report.missing_combinations) == 239
    assert result.report.missing_combinations[0].service == "auth-api"
    assert result.report.missing_combinations[0].date == "2026-10-02"


def test_real_dataset_counts_correction_and_raw_file_immutability() -> None:
    original_bytes = DATASET_PATH.read_bytes()
    raw_records = json.loads(original_bytes)
    original_records = deepcopy(raw_records)

    result = run_data_quality_pipeline(raw_records)

    assert raw_records == original_records
    assert DATASET_PATH.read_bytes() == original_bytes
    assert result.report.raw_record_count == 241
    assert result.report.cleaned_record_count == 240
    assert result.report.issue_counts["exact_duplicate"] == 1
    assert result.report.issue_counts["null_latency"] == 2
    assert result.report.issue_counts["negative_cost"] == 1
    assert len(result.report.corrections) == 1
    assert result.report.missing_combinations == []
