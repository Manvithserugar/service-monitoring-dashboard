from datetime import date

from pydantic import BaseModel, ConfigDict

from app.schemas.analytics import AnalyticsKpis, ServiceBreakdownRow, TimeSeriesPoint
from app.schemas.data_quality import CorrectionEntry, MissingCombination, QualityIssue
from app.schemas.insights import OperationalInsight


class ApiErrorDetail(BaseModel):
    parameter: str
    message: str


class ApiErrorBody(BaseModel):
    code: str
    message: str
    details: list[ApiErrorDetail]


class ApiErrorResponse(BaseModel):
    error: ApiErrorBody


class UsageFilters(BaseModel):
    service: str | None
    start_date: date | None
    end_date: date | None


class UsageMetadata(BaseModel):
    all_services: list[str]
    data_start_date: date | None
    data_end_date: date | None


class DataQualitySummary(BaseModel):
    raw_record_count: int
    cleaned_record_count: int
    issue_counts: dict[str, int]
    corrections: list[CorrectionEntry]
    missing_combinations: list[MissingCombination]
    issues: list[QualityIssue]


class UsageResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    filters: UsageFilters
    meta: UsageMetadata
    kpis: AnalyticsKpis
    service_breakdown: list[ServiceBreakdownRow]
    time_series: list[TimeSeriesPoint]
    insights: list[OperationalInsight]
    data_quality: DataQualitySummary
