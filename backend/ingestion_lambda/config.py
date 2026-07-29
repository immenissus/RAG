import os


class Settings:
    database_url: str = os.environ.get("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/rag")
    qdrant_url: str = os.environ.get("QDRANT_URL", "http://localhost:6333")
    qdrant_collection: str = os.environ.get("QDRANT_COLLECTION", "rag")
    embedding_model: str = os.environ.get("JINA_EMBEDDING_MODEL", "jina-embeddings-v5-text-small")
    embedding_dim: int = int(os.environ.get("EMBEDDING_DIM", "768"))
    jina_api_key: str = os.environ.get("JINA_API_KEY", "")
    s3_bucket: str = os.environ.get("S3_BUCKET", "")
    chunk_size: int = int(os.environ.get("CHUNK_SIZE", "800"))
    chunk_overlap: int = int(os.environ.get("CHUNK_OVERLAP", "100"))


settings = Settings()
