from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/rag"

    llm_provider: str = "openrouter"
    openrouter_api_key: str = ""
    openrouter_model: str = "openai/gpt-4o-mini"
    llm_model: str = "openrouter/openai/gpt-4o-mini"

    embedding_provider: str = "openai"
    openai_api_key: str = ""
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dim: int = 768

    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "pdf_chunks"

    s3_bucket: str = ""
    s3_endpoint_url: str = ""
    aws_region: str = "us-east-1"
    storage_backend: str = "local"
    local_storage_path: str = "/data/pdfs"

    jwt_secret: str = "change-me-in-production"

    max_file_size_mb: int = 25
    max_files_per_upload: int = 20
    chunk_size: int = 800
    chunk_overlap: int = 100
    retrieval_top_k: int = 6

    class Config:
        env_file = ".env"


settings = Settings()
