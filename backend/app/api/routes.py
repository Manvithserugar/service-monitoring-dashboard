from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_data_quality_result
from app.api.errors import ApiInputError
from app.schemas.data_quality import DataQualityResult
from app.schemas.health import HealthResponse
from app.schemas.usage import ApiErrorDetail, ApiErrorResponse, UsageResponse
from app.services.data_quality import EXPECTED_SERVICES
from app.services.usage import build_usage_response

api_router = APIRouter()


@api_router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@api_router.get(
    "/usage",
    response_model=UsageResponse,
    responses={422: {"model": ApiErrorResponse}},
)
async def usage(
    service: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    data: DataQualityResult = Depends(get_data_quality_result),
) -> UsageResponse:
    if service is not None and service not in EXPECTED_SERVICES:
        valid_services = ", ".join(EXPECTED_SERVICES)
        raise ApiInputError(
            [
                ApiErrorDetail(
                    parameter="service",
                    message=f"Unknown service '{service}'. Valid services: {valid_services}.",
                )
            ]
        )
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiInputError(
            [
                ApiErrorDetail(
                    parameter="start_date",
                    message="start_date must be on or before end_date.",
                )
            ]
        )
    return build_usage_response(data, service, start_date, end_date)
