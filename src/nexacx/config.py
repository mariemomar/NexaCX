from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "NexaCX"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment mode
    DEBUG: bool = False
    ENVIRONMENT: str = "development"

    # Database & Vector Stores
    DATABASE_URL: str
    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333

    # LLM & Agent Providers
    OPENAI_API_KEY: str

    SECRET_KEY: str
    TOKEN_ALGORITHM:str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()