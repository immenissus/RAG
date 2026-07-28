from pydantic_settings import BaseSettings
from pydantic import computed_field


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/rag"

    llm_provider: str = "openrouter"
    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-4o-mini"

    embedding_provider: str = "gemini"
    openai_api_key: str = ""
    openai_embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 3072

    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "rag"

    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    storage_backend: str = "s3"
    local_storage_path: str = "/data/pdfs"

    jwt_secret: str = "change-me-in-production"

    max_file_size_mb: int = 25
    max_files_per_upload: int = 20
    chunk_size: int = 800
    chunk_overlap: int = 100
    retrieval_top_k: int = 6

    @computed_field
    @property
    def llm_model(self) -> str:
        return f"openrouter/{self.openrouter_model}"

    @computed_field
    @property
    def embedding_model(self) -> str:
        return f"gemini/{self.openai_embedding_model}"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
