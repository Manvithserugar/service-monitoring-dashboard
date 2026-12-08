from collections import Counter, defaultdict
from datetime import date
from statistics import median
from typing import Any

from pydantic import ValidationError

from app.schemas.data_quality import (
    CleanedUsageRecord,
    CorrectionEntry,
    DataQualityReport,
    DataQualityResult,
    MissingCombination,
    QualityIssue,
    RawUsageRecord,
    UsageRecord,
)

EXPECTED_SERVICES = (
    "auth-api",
    "payments-api",
    "search",
    "notifications",
    "reports",
    "media-resize",
    "web-gateway",
    "ledger",
)
WINDOW_START = date(2026, 10, 1)
WINDOW_END = date(2026, 10, 30)
SUSPECT_DATE = date(2026, 10, 19)
SUSPECT_SOURCE_SERVICE = "payments-api"
SUSPECT_TARGET_SERVICE = "web-gateway"
METRIC_FIELDS = ("requests", "p95_ms", "cost_usd")


def _issue(
    issue_type: str,
    service: str | None,
    record_date: date | str | None,
    action: str,
    reason: str,
    source_index: int | None = None,
) -> QualityIssue:
    return QualityIssue(
        type=issue_type,
        service=service,
        date=record_date.isoformat() if isinstance(record_date, date) else record_date,
        action_taken=action,  # type: ignore[arg-type]
        reason=reason,
        source_index=source_index,
    )


def _raw_value(raw: object, key: str) -> object:
    return raw.get(key) if isinstance(raw, dict) else None


def _validate_record(
    raw: object, source_index: int
) -> tuple[UsageRecord | None, list[QualityIssue]]:
    try:
        parsed = RawUsageRecord.model_validate(raw)
    except ValidationError as error:
        reasons = []
        for detail in error.errors(include_url=False):
            location = ".".join(str(part) for part in detail["loc"]) or "record"
            if detail["type"] == "missing":
                reasons.append(f"missing required field '{location}'")
            else:
                reasons.append(f"invalid type or value for '{location}': {detail['msg']}")
        raw_service = _raw_value(raw, "service")
        raw_date = _raw_value(raw, "date")
        return None, [
            _issue(
                "invalid_record",
                raw_service if isinstance(raw_service, str) else None,
                raw_date if isinstance(raw_date, str) else None,
                "removed",
                "; ".join(reasons),
                source_index,
            )
        ]

    try:
        record_date = date.fromisoformat(parsed.date)
        if record_date.isoformat() != parsed.date:
            raise ValueError("date must use YYYY-MM-DD format")
    except ValueError as error:
        return None, [
            _issue(
                "invalid_date",
                parsed.service,
                parsed.date,
                "removed",
                f"invalid ISO date: {error}",
                source_index,
            )
        ]

    invalid_counts = []
    if parsed.requests < 0:
        invalid_counts.append(("negative_requests", parsed.requests))
    if parsed.errors < 0:
        invalid_counts.append(("negative_errors", parsed.errors))
    if invalid_counts:
        return None, [
            _issue(
                issue_type,
                parsed.service,
                record_date,
                "removed",
                f"{issue_type.removeprefix('negative_')} must be non-negative; received {value}",
                source_index,
            )
            for issue_type, value in invalid_counts
        ]

    return (
        UsageRecord(
            source_index=source_index,
            date=record_date,
            service=parsed.service,
            region=parsed.region,
            requests=parsed.requests,
            errors=parsed.errors,
            p95_ms=parsed.p95_ms,
            cost_usd=parsed.cost_usd,
        ),
        [],
    )


def _normalize_service(record: UsageRecord) -> tuple[UsageRecord, QualityIssue | None]:
    normalized = record.service.strip().lower()
    updated = record.model_copy(update={"service": normalized})
    if normalized == record.service:
        return updated, None
    return updated, _issue(
        "service_normalized",
        normalized,
        record.date,
        "corrected",
        f"normalized service from {record.service!r} to {normalized!r}",
        record.source_index,
    )


def _record_values(record: UsageRecord) -> tuple[object, ...]:
    return (
        record.date,
        record.service,
        record.region,
        record.requests,
        record.errors,
        record.p95_ms,
        record.cost_usd,
    )


def _remove_exact_duplicates(
    records: list[UsageRecord], issues: list[QualityIssue]
) -> list[UsageRecord]:
    retained: list[UsageRecord] = []
    seen: set[tuple[object, ...]] = set()
    for record in records:
        values = _record_values(record)
        if values in seen:
            issues.append(
                _issue(
                    "exact_duplicate",
                    record.service,
                    record.date,
                    "removed",
                    "exact duplicate removed; first copy retained",
                    record.source_index,
                )
            )
            continue
        seen.add(values)
        retained.append(record)
    return retained


def _metric_profile(records: list[UsageRecord], service: str) -> dict[str, dict[str, float]]:
    profile: dict[str, dict[str, float]] = {}
    for metric in METRIC_FIELDS:
        values = [
            float(getattr(record, metric))
            for record in records
            if record.service == service
            and record.date != SUSPECT_DATE
            and getattr(record, metric) is not None
        ]
        if values:
            profile[metric] = {
                "min": min(values),
                "median": float(median(values)),
                "max": max(values),
            }
    return profile


def _outside_profile(value: float, bounds: dict[str, float]) -> bool:
    return value < bounds["min"] or value > bounds["max"]


def _consider_mislabel(
    records: list[UsageRecord], original_service: dict[int, str]
) -> tuple[list[UsageRecord], list[QualityIssue], list[CorrectionEntry]]:
    candidates = [
        record
        for record in records
        if record.service == SUSPECT_SOURCE_SERVICE and record.date == SUSPECT_DATE
    ]
    if not candidates:
        return records, [], []

    source_profile = _metric_profile(records, SUSPECT_SOURCE_SERVICE)
    target_profile = _metric_profile(records, SUSPECT_TARGET_SERVICE)
    suspicious = [
        record
        for record in candidates
        if all(
            getattr(record, metric) is not None
            and metric in source_profile
            and _outside_profile(float(getattr(record, metric)), source_profile[metric])
            for metric in METRIC_FIELDS
        )
    ]
    issues: list[QualityIssue] = []
    corrections: list[CorrectionEntry] = []
    if not suspicious:
        return records, issues, corrections

    target_date_present = any(
        record.service == SUSPECT_TARGET_SERVICE and record.date == SUSPECT_DATE
        for record in records
    )
    candidate = suspicious[0] if len(suspicious) == 1 else None
    target_match = candidate is not None and all(
        metric in target_profile
        and getattr(candidate, metric) is not None
        and target_profile[metric]["min"]
        <= float(getattr(candidate, metric))
        <= target_profile[metric]["max"]
        for metric in METRIC_FIELDS
    )
    regions_match = candidate is not None and any(
        record.service == SUSPECT_TARGET_SERVICE
        and record.date != SUSPECT_DATE
        and record.region == candidate.region
        for record in records
    )
    source_mismatch = candidate is not None and all(
        metric in source_profile
        and _outside_profile(float(getattr(candidate, metric)), source_profile[metric])
        for metric in METRIC_FIELDS
    )
    can_correct = (
        candidate is not None
        and len(suspicious) == 1
        and not target_date_present
        and target_match
        and regions_match
        and source_mismatch
    )

    if can_correct and candidate is not None:
        corrected_records = [
            record.model_copy(update={"service": SUSPECT_TARGET_SERVICE})
            if record.source_index == candidate.source_index
            else record
            for record in records
        ]
        evidence: dict[str, Any] = {
            "target_service_missing_on_date": True,
            "candidate_metrics": {metric: getattr(candidate, metric) for metric in METRIC_FIELDS},
            "target_service_profile": target_profile,
            "labelled_service_profile": source_profile,
            "region_matches_target_history": True,
        }
        reason = (
            "the target service has no record on this date; all three metrics are within its "
            "historical ranges and outside the labelled service's ranges"
        )
        raw_name = original_service.get(candidate.source_index, candidate.service)
        corrections.append(
            CorrectionEntry(
                source_index=candidate.source_index,
                date=candidate.date.isoformat(),
                original_value=raw_name,
                corrected_value=SUSPECT_TARGET_SERVICE,
                evidence=evidence,
                reason=reason,
            )
        )
        issues.append(
            _issue(
                "correction",
                SUSPECT_TARGET_SERVICE,
                candidate.date,
                "corrected",
                reason,
                candidate.source_index,
            )
        )
        return corrected_records, issues, corrections

    for record in suspicious:
        if len(suspicious) > 1:
            reason = "multiple suspicious candidates make the correction ambiguous"
        elif target_date_present:
            reason = "target service already has a record on this date"
        elif not target_profile:
            reason = "insufficient target-service history to establish a metric match"
        elif not target_match:
            reason = "candidate metrics do not all fit the target service's historical ranges"
        elif not regions_match:
            reason = "candidate region does not match the target service's historical regions"
        else:
            reason = "candidate metrics do not clearly distinguish the target from the label"
        issues.append(
            _issue(
                "suspected_mislabel",
                record.service,
                record.date,
                "flagged",
                reason,
                record.source_index,
            )
        )
    return records, issues, corrections


def _conflicting_record_indexes(records: list[UsageRecord], issues: list[QualityIssue]) -> set[int]:
    by_key: dict[tuple[str, date], list[UsageRecord]] = defaultdict(list)
    for record in records:
        by_key[(record.service, record.date)].append(record)

    conflicting: set[int] = set()
    for (service, record_date), group in by_key.items():
        if len(group) < 2:
            continue
        conflicting.update(record.source_index for record in group)
        for record in group:
            issues.append(
                _issue(
                    "conflicting_duplicate",
                    service,
                    record_date,
                    "excluded",
                    "records share a service/date but have different values; retained and excluded "
                    "from analytics",
                    record.source_index,
                )
            )
    return conflicting


def _quality_flags(
    records: list[UsageRecord], issues: list[QualityIssue]
) -> tuple[set[int], set[int]]:
    unknown_indexes: set[int] = set()
    invalid_cost_indexes: set[int] = set()
    for record in records:
        if record.service not in EXPECTED_SERVICES:
            unknown_indexes.add(record.source_index)
            issues.append(
                _issue(
                    "unknown_service",
                    record.service,
                    record.date,
                    "flagged",
                    "service is not in the expected service list; retained outside analytics",
                    record.source_index,
                )
            )
        if record.p95_ms is None:
            issues.append(
                _issue(
                    "null_latency",
                    record.service,
                    record.date,
                    "flagged",
                    "p95_ms is null and remains null; exclude it from latency calculations",
                    record.source_index,
                )
            )
        if record.cost_usd < 0:
            invalid_cost_indexes.add(record.source_index)
            issues.append(
                _issue(
                    "negative_cost",
                    record.service,
                    record.date,
                    "excluded",
                    f"negative cost {record.cost_usd} is invalid for cost totals; record retained",
                    record.source_index,
                )
            )
        if record.errors > record.requests:
            issues.append(
                _issue(
                    "errors_exceed_requests",
                    record.service,
                    record.date,
                    "flagged",
                    f"errors ({record.errors}) exceed requests ({record.requests}); "
                    "record retained",
                    record.source_index,
                )
            )
    return unknown_indexes, invalid_cost_indexes


def _find_missing_combinations(records: list[CleanedUsageRecord]) -> list[MissingCombination]:
    present = {
        (record.service, record.date)
        for record in records
        if record.is_analytics_valid and WINDOW_START <= record.date <= WINDOW_END
    }
    missing = [
        MissingCombination(service=service, date=day.isoformat())
        for service in EXPECTED_SERVICES
        for day_number in range(1, 31)
        if (service, day := date(2026, 10, day_number)) not in present
    ]
    return missing


def run_data_quality_pipeline(raw_records: object) -> DataQualityResult:
    """Validate and clean parsed raw records without mutating the input."""
    issues: list[QualityIssue] = []
    corrections: list[CorrectionEntry] = []
    if not isinstance(raw_records, list):
        issues.append(
            _issue(
                "invalid_document",
                None,
                None,
                "removed",
                "expected the raw JSON document to contain an array of records",
            )
        )
        raw_rows: list[object] = []
    else:
        raw_rows = raw_records

    valid_records: list[UsageRecord] = []
    original_service: dict[int, str] = {}
    rejected_indexes: set[int] = set()
    for source_index, raw in enumerate(raw_rows, start=1):
        record, validation_issues = _validate_record(raw, source_index)
        if validation_issues:
            issues.extend(validation_issues)
            rejected_indexes.add(source_index)
            continue
        if record is None:
            continue
        original_service[source_index] = record.service
        normalized, normalization_issue = _normalize_service(record)
        valid_records.append(normalized)
        if normalization_issue is not None:
            issues.append(normalization_issue)

    deduplicated = _remove_exact_duplicates(valid_records, issues)
    corrected_records, correction_issues, corrections = _consider_mislabel(
        deduplicated, original_service
    )
    issues.extend(correction_issues)
    conflicting_indexes = _conflicting_record_indexes(corrected_records, issues)
    unknown_indexes, invalid_cost_indexes = _quality_flags(corrected_records, issues)

    cleaned_records = [
        CleanedUsageRecord(
            **record.model_dump(),
            is_cost_valid=record.source_index not in invalid_cost_indexes,
            is_analytics_valid=(
                record.source_index not in conflicting_indexes
                and record.source_index not in unknown_indexes
            ),
        )
        for record in corrected_records
    ]
    counts = Counter(issue.type for issue in issues)
    report = DataQualityReport(
        raw_record_count=len(raw_rows),
        cleaned_record_count=len(cleaned_records),
        rejected_record_count=len(rejected_indexes),
        issue_counts=dict(sorted(counts.items())),
        issues=issues,
        corrections=corrections,
        missing_combinations=_find_missing_combinations(cleaned_records),
    )
    return DataQualityResult(records=cleaned_records, report=report)
