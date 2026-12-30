from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings

DEFAULT_EXECUTION_CACHE_MAX_BYTES = 150 * 1024 * 1024
DEFAULT_EXECUTION_CACHE_MAX_PER_RUN_BYTES = 25 * 1024 * 1024
DEFAULT_EXECUTION_CACHE_MAX_RAW_PER_RUN_BYTES = 15 * 1024 * 1024

_CACHE_LIMIT_DEFAULTS = {
    "execution_cache_max_bytes": DEFAULT_EXECUTION_CACHE_MAX_BYTES,
    "execution_cache_max_per_run_bytes": DEFAULT_EXECUTION_CACHE_MAX_PER_RUN_BYTES,
    "execution_cache_max_raw_per_run_bytes": DEFAULT_EXECUTION_CACHE_MAX_RAW_PER_RUN_BYTES,
}


class Settings(BaseSettings):
    cors_origins: list[str] = ["http://localhost:3100"]
    database_url: str = "postgresql://postgres:postgres@localhost:5432/imagelab_db"
    debug: bool = False
    execution_cache_max_bytes: int = DEFAULT_EXECUTION_CACHE_MAX_BYTES
    execution_cache_max_per_run_bytes: int = DEFAULT_EXECUTION_CACHE_MAX_PER_RUN_BYTES
    execution_cache_max_raw_per_run_bytes: int = DEFAULT_EXECUTION_CACHE_MAX_RAW_PER_RUN_BYTES

    @field_validator(
        "execution_cache_max_bytes",
        "execution_cache_max_per_run_bytes",
        "execution_cache_max_raw_per_run_bytes",
        mode="before",
    )
    @classmethod
    def _validate_cache_byte_limit(cls, value: object, info) -> int:
        default = _CACHE_LIMIT_DEFAULTS[info.field_name]
        if value is None or isinstance(value, bool):
            return default
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return default
            value = raw
        try:
            parsed = int(value)
        except (ValueError, TypeError):
            return default
        return parsed if parsed > 0 else default

    model_config = {
        "env_file": ".env",
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()
