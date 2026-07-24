# PDF RAG Chat Application

Upload PDFs, index them into a vector database, and chat with an LLM that answers questions grounded in your documents with citations.

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Qdrant, LiteLLM (OpenAI/OpenRouter/Bedrock), PostgreSQL, SQLAlchemy
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS
- **Infrastructure:** Docker Compose (local), Terraform (AWS), LocalStack (S3 emulation)

## Features

- **JWT Authentication** — Register, login, protected endpoints via fastapi-users
- **Async Document Ingestion** — S3 presigned URLs + Lambda worker for PDF processing
- **RAG Chat** — Streaming responses with source citations
- **Multi-provider LLM** — LiteLLM supports OpenAI, OpenRouter, Bedrock via model string
- **Rate Limiting** — slowapi on chat and upload endpoints
- **Structured Logging** — JSON logs with automatic secret redaction
- **Health Checks** — PostgreSQL and Qdrant connectivity verification
- **Error Handling** — Centralized exception hierarchy with meaningful error messages

## Quick Start

### 1. Set up environment

```bash
cp .env.example .env
# Edit .env with your API keys:
#   OPENROUTER_API_KEY=your_key
#   OPENAI_API_KEY=your_key
#   JWT_SECRET=your_secret
```

### 2. Run with Docker Compose

```bash
docker compose up --build
```

- **Frontend:** http://localhost
- **Backend API:** http://localhost:8000
- **Backend Docs:** http://localhost:8000/docs
- **Qdrant Dashboard:** http://localhost:6333/dashboard
- **PostgreSQL:** localhost:5432
- **LocalStack (S3):** localhost:4566

### 3. Development mode (hot reload)

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

- **Frontend:** http://localhost:5173
- **Backend:** http://localhost:8000/docs

## API Endpoints

### Authentication

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/auth/register` | Register new user |
| `POST` | `/auth/jwt/login` | Login, get JWT token |
| `POST` | `/auth/jwt/logout` | Logout, invalidate token |
| `GET` | `/auth/me` | Get current user |

### Documents

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/documents/presign` | Get presigned S3 upload URL |
| `POST` | `/documents/{id}/complete` | Mark upload complete, start ingestion |
| `GET` | `/documents/{id}` | Get document status (polling) |
| `GET` | `/documents` | List user's documents |
| `DELETE` | `/documents/{id}` | Delete document |
| `POST` | `/documents/upload` | Legacy direct upload (backward compat) |

### Chat

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/chat` | Chat with RAG (streaming) |
| `GET` | `/chat/{id}/history` | Get conversation history |
| `GET` | `/chat/{id}/sources` | Get sources from last response |

### System

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check (Postgres + Qdrant) |
| `GET` | `/` | API info |

## Configuration

Environment variables (set in `.env`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://postgres:postgres@postgres:5432/rag` |
| `JWT_SECRET` | JWT signing secret | `change-me-in-production` |
| `LLM_MODEL` | LiteLLM model string | `openrouter/openai/gpt-4o-mini` |
| `EMBEDDING_MODEL` | LiteLLM embedding model | `openai/text-embedding-3-small` |
| `EMBEDDING_DIM` | Embedding vector dimension | `768` |
| `OPENAI_API_KEY` | OpenAI API key (also used for OpenRouter) | - |
| `QDRANT_URL` | Qdrant endpoint | `http://qdrant:6333` |
| `QDRANT_COLLECTION` | Qdrant collection name | `rag` |
| `S3_BUCKET` | S3 bucket for PDF uploads | `rag-uploads` |
| `S3_ENDPOINT_URL` | S3 endpoint (LocalStack for dev) | - |
| `STORAGE_BACKEND` | `local` or `s3` | `local` |

## Error Handling

All services raise typed exceptions that map to HTTP status codes:

| Exception | Status | When |
|-----------|--------|------|
| `LLMError` | 502 | LLM provider fails |
| `EmbeddingError` | 502 | Embedding service fails |
| `VectorStoreError` | 502 | Qdrant operation fails |
| `PDFProcessingError` | 422 | PDF parsing/chunking fails |
| `StorageError` | 502 | S3 operation fails |
| `DocumentNotFoundError` | 404 | Document doesn't exist |
| `DocumentAccessDeniedError` | 403 | User doesn't own document |

Error responses follow the format:
```json
{
  "error": "User-friendly message",
  "detail": "Technical details for debugging"
}
```

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, middleware, exception handlers
│   │   ├── config.py            # Settings (pydantic-settings)
│   │   ├── database.py          # Async SQLAlchemy engine + session
│   │   ├── auth.py              # fastapi-users JWT setup
│   │   ├── exceptions.py        # Custom exception hierarchy
│   │   ├── logging_config.py    # JSON logging with redaction
│   │   ├── models/
│   │   │   ├── user.py          # User SQLAlchemy model
│   │   │   ├── document.py      # Document SQLAlchemy model
│   │   │   └── schemas.py       # Pydantic response schemas
│   │   ├── crud/
│   │   │   └── documents.py     # Document CRUD operations
│   │   ├── routers/
│   │   │   ├── chat.py          # Chat endpoints (streaming)
│   │   │   ├── documents.py     # Document upload/manage endpoints
│   │   │   └── health.py        # Health check endpoint
│   │   └── services/
│   │       ├── llm.py           # LiteLLM chat completion
│   │       ├── embeddings.py    # LiteLLM embeddings
│   │       ├── vectorstore.py   # Qdrant vector operations
│   │       ├── pdf.py           # PDF text extraction + chunking
│   │       ├── s3.py            # S3 presigned URLs + download
│   │       └── storage.py       # Local/S3 file storage
│   ├── ingestion_lambda/        # Lambda worker for async PDF processing
│   │   ├── Dockerfile
│   │   ├── handler.py           # Lambda handler
│   │   ├── models.py            # Shared SQLAlchemy models
│   │   ├── config.py            # Lambda-specific config
│   │   └── requirements.txt
│   ├── tests/
│   │   ├── conftest.py          # Test fixtures (async client, auth helpers)
│   │   ├── test_auth.py         # Auth tests (register, login, JWT, scoping)
│   │   ├── test_documents.py    # Document CRUD + owner scoping tests
│   │   ├── test_ingestion.py    # Status transitions + idempotency tests
│   │   └── test_health.py       # Health endpoint tests
│   ├── Dockerfile
│   ├── entrypoint.sh
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Main component
│   │   ├── components/          # UI components
│   │   ├── lib/api.ts           # API client
│   │   └── types/               # TypeScript types
│   ├── Dockerfile
│   └── nginx.conf
├── terraform/                   # AWS IaC
├── docker-compose.yml           # Local dev stack
├── docker-compose.dev.yml       # Hot reload overrides
└── .env                         # Environment variables (not committed)
```

## Testing

```bash
# Run tests inside Docker
docker compose exec backend pytest tests/ -v

# Run specific test file
docker compose exec backend pytest tests/test_auth.py -v
```

## AWS Deployment

```bash
cd terraform
terraform init
terraform plan -var="environment=prod"
terraform apply -var="environment=prod"
```

Then push images to ECR and update ECS services.
