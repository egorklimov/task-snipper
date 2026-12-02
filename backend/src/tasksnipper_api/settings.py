from pathlib import Path
from typing import Annotated, Self, override

from pydantic import (
    BaseModel,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveFloat,
    PositiveInt,
    SecretStr,
)
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)
from sqlalchemy.engine import URL, make_url


class DatabasePoolSettings(BaseModel):
    pool_size: PositiveInt
    max_overflow: Annotated[int, Field(ge=-1)]
    pool_timeout: NonNegativeFloat
    pool_recycle: Annotated[int, Field(ge=-1)]
    pool_pre_ping: bool
    application_name: Annotated[str, Field(min_length=1)]


class RedisConnectionSettings(BaseModel):
    max_connections: PositiveInt
    socket_connect_timeout: PositiveFloat
    socket_timeout: PositiveFloat
    retry_attempts: NonNegativeInt


class RedisCacheSettings(RedisConnectionSettings):
    ttl_seconds: PositiveInt


class RedisBrokerSettings(RedisConnectionSettings):
    namespace: Annotated[str, Field(min_length=1)]


class IngestionSettings(BaseModel):
    temporal_address: str
    temporal_namespace: str
    task_queue: str
    jira_url: str
    youtrack_address: Annotated[str, Field(min_length=1)]
    youtrack_fallback_address: Annotated[str, Field(min_length=1)] | None = None
    youtrack_max_attempts: Annotated[int, Field(ge=1, le=10)]
    youtrack_retry_base_delay: PositiveFloat
    youtrack_retry_max_delay: PositiveFloat
    youtrack_failure_threshold: PositiveInt
    youtrack_circuit_cooldown: PositiveFloat
    account: str
    requests_per_second: PositiveInt
    request_timeout: PositiveFloat
    page_size: Annotated[int, Field(ge=1, le=100)]


class TaggingSettings(BaseModel):
    enabled: bool
    temporal_address: str
    temporal_namespace: str
    task_queue: str
    ollama_url: str
    model: str
    request_timeout: PositiveFloat
    concurrency: PositiveInt


class AssistantSettings(BaseModel):
    enabled: bool
    user_id: PositiveInt | None = None
    user_ids: dict[PositiveInt, PositiveInt] = Field(default_factory=dict[PositiveInt, PositiveInt])
    temporal_address: str
    temporal_namespace: str
    task_queue: str
    ollama_url: str
    chat_model: str
    embedding_model: str
    request_timeout: PositiveFloat

    def user_id_for(self, organization_id: int) -> int | None:
        return self.user_ids.get(organization_id, self.user_id)


class AuthSettings(BaseModel):
    session_seconds: PositiveInt = 604800
    invitation_seconds: PositiveInt = 259200
    secure_cookie: bool = True
    origin: str | None = None


class RuntimeSettings(BaseModel):
    run_dispatchers: bool = True


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="_",
        env_nested_max_split=1,
        extra="ignore",
    )

    database_url: SecretStr
    redis_url: SecretStr
    analytics_statement_timeout_ms: PositiveInt
    api_db: DatabasePoolSettings
    analytics_db: DatabasePoolSettings
    redis_cache: RedisCacheSettings
    redis_broker: RedisBrokerSettings
    ingestion: IngestionSettings
    ingestion_db: DatabasePoolSettings
    tagging: TaggingSettings
    tagging_db: DatabasePoolSettings
    assistant: AssistantSettings
    auth: AuthSettings = AuthSettings()
    runtime: RuntimeSettings = RuntimeSettings()

    @classmethod
    @override
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
            TomlConfigSettingsSource(
                settings_cls,
                toml_file=[Path(__file__).with_name("application.toml"), Path("application.toml")],
                deep_merge=True,
            ),
        )

    @classmethod
    def load(cls) -> Self:
        # Pydantic fills the required fields from the configured sources.
        return cls()  # pyright: ignore[reportCallIssue]

    def get_db_url(self) -> URL:
        return make_url(self.database_url.get_secret_value())
