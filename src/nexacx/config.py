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
    QDRANT_URL : str = "http://localhost:6333"
    QDRANT_COLLECTION : str = "nexacx_knowledge_base"

    GROQ_API_KEY : str = None
    
    # LLM & Agent Providers
    OPENAI_API_KEY: str

    SECRET_KEY: str
    TOKEN_ALGORITHM:str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SESSION_EXPIRE_HOURS:int = 2

    # ["OPENAI" , "COHERE" , "OLLAMA"]
    LLM_PROVIDER : str = ""

    # openai
    OPENAI_API_KEY : str = ""
    OPENAI_MODEL : str = ""
    # cohere
    COHERE_API_KEY : str = ""
    COHERE_MODEL : str = ""

    COHERE_RAG_MODEL : str = "command-xlarge-nightly"
    LLM_MAX_TOKENS : int = 2048

    LLM_TEMPERATURE : float = 0.7
    LLM_TIMEOUT : float = 30.0

    EMBED_MODEL : str =  "embed-english-v3.0"
    EMBED_DIM : int = 1024
    RERANK_MODEL: str = "rerank-v3.5"
    
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()