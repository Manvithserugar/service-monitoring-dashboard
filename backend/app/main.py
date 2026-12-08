from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import ApiInputError, handle_api_input_error, handle_request_validation_error
from app.api.routes import api_router
from app.core.settings import get_settings

settings = get_settings()

app = FastAPI(title="Service Monitoring Dashboard API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(ApiInputError, handle_api_input_error)
app.add_exception_handler(RequestValidationError, handle_request_validation_error)
app.include_router(api_router, prefix="/api")
