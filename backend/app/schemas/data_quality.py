from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RawUsageRecord(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore", frozen=True)

    date: str
    service: str
    region: str
    requests: int
    errors: int
    p95_ms: float | None = Field(allow_inf_nan=False)
    cost_usd: float = Field(allow_inf_nan=False)


class UsageRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_index: int
    date: date
    service: str
    region: str
    requests: int
    errors: int
    p95_ms: float | None
    cost_usd: float


class CleanedUsageRecord(UsageRecord):
    is_cost_valid: bool = True
    is_analytics_valid: bool = True


class QualityIssue(BaseModel):
    type: str
    service: str | None
    date: str | None
    action_taken: Literal["removed", "flagged", "excluded", "corrected"]
    reason: str
    source_index: int | None = None


class CorrectionEntry(BaseModel):
    type: Literal["correction"] = "correction"
    source_index: int
    date: str
    original_value: str
    corrected_value: str
    evidence: dict[str, object]
    reason: str


class MissingCombination(BaseModel):
    service: str
    date: str


class DataQualityReport(BaseModel):
    raw_record_count: int
    cleaned_record_count: int
    rejected_record_count: int
    issue_counts: dict[str, int]
    issues: list[QualityIssue]
    corrections: list[CorrectionEntry]
    missing_combinations: list[MissingCombination]


class DataQualityResult(BaseModel):
    records: list[CleanedUsageRecord]
    report: DataQualityReport
