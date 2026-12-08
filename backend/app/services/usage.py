from datetime import date

from app.schemas.data_quality import DataQualityResult
from app.schemas.usage import (
    DataQualitySummary,
    UsageFilters,
    UsageMetadata,
    UsageResponse,
)
from app.services.analytics import calculate_analytics
from app.services.data_quality import EXPECTED_SERVICES
from app.services.insights import generate_insights


def build_usage_response(
    data: DataQualityResult,
    service: str | None,
    start_date: date | None,
    end_date: date | None,
) -> UsageResponse:
    """Combine the existing pipeline, analytics, and insight results for the API."""
    analytics = calculate_analytics(data.records, service, start_date, end_date)
    insight_result = generate_insights(
        data.records,
        data.report,
        service,
        start_date,
        end_date,
    )
    record_dates = [record.date for record in data.records]
    return UsageResponse(
        filters=UsageFilters(
            service=service,
            start_date=start_date,
            end_date=end_date,
        ),
        meta=UsageMetadata(
            all_services=list(EXPECTED_SERVICES),
            data_start_date=min(record_dates) if record_dates else None,
            data_end_date=max(record_dates) if record_dates else None,
        ),
        kpis=analytics.kpis,
        service_breakdown=insight_result.service_breakdown,
        time_series=analytics.time_series,
        insights=insight_result.insights,
        data_quality=DataQualitySummary(
            raw_record_count=data.report.raw_record_count,
            cleaned_record_count=data.report.cleaned_record_count,
            issue_counts=data.report.issue_counts,
            corrections=data.report.corrections,
            missing_combinations=data.report.missing_combinations,
            issues=data.report.issues,
        ),
    )
