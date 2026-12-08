import json
from functools import lru_cache

from app.core.settings import get_settings
from app.schemas.data_quality import DataQualityResult
from app.services.data_quality import run_data_quality_pipeline


def _load_data_quality_result() -> DataQualityResult:
    raw_records = json.loads(get_settings().data_file.read_text(encoding="utf-8"))
    return run_data_quality_pipeline(raw_records)


@lru_cache(maxsize=1)
def _get_cached_data_quality_result() -> DataQualityResult:
    return _load_data_quality_result()


async def get_data_quality_result() -> DataQualityResult:
    """Provide the cached quality result as an overridable async dependency."""
    return _get_cached_data_quality_result()
