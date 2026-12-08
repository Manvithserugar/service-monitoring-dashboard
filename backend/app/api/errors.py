from collections.abc import Sequence

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.schemas.usage import ApiErrorDetail, ApiErrorResponse


class ApiInputError(Exception):
    def __init__(self, details: Sequence[ApiErrorDetail]) -> None:
        self.details = list(details)


async def handle_api_input_error(_: Request, error: ApiInputError) -> JSONResponse:
    payload = ApiErrorResponse(
        error={
            "code": "invalid_request",
            "message": "Request validation failed",
            "details": error.details,
        }
    )
    return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))


async def handle_request_validation_error(
    _: Request, error: RequestValidationError
) -> JSONResponse:
    details = [
        ApiErrorDetail(
            parameter=".".join(str(part) for part in issue["loc"][1:]),
            message=issue["msg"],
        )
        for issue in error.errors()
    ]
    payload = ApiErrorResponse(
        error={
            "code": "invalid_request",
            "message": "Request validation failed",
            "details": details,
        }
    )
    return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))
