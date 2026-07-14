# PDF RAG Chat Application

Upload PDFs, index them into a vector database, and chat with an LLM that answers questions grounded in your documents with citations.

## Tech Stack

- **Backend:** Python 3.11, FastAPI, Qdrant, OpenAI embeddings, OpenRouter LLM
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS
- **Infrastructure:** Docker Compose (local), Terraform (AWS)

## Quick Start

### 1. Set up environment

```bash
cp .env.example .env
# Edit .env with your API keys:
#   OPENROUTER_API_KEY=your_key
#   OPENAI_API_KEY=your_key
```

### 2. Run with Docker Compose

```bash
docker compose up --build
```

- **Frontend:** http://localhost
- **Backend API:** http://localhost:8000
- **Qdrant Dashboard:** http://localhost:6333/dashboard

### 3. Development mode (hot reload)

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

- **Frontend:** http://localhost:5173
- **Backend:** http://localhost:8000/docs

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/documents/upload` | Upload PDF files |
| `GET` | `/documents` | List documents |
| `DELETE` | `/documents/{id}` | Delete document |
| `POST` | `/chat` | Chat with RAG (streaming) |
| `GET` | `/chat/{id}/history` | Get conversation history |
| `GET` | `/health` | Health check |

## Configuration

Environment variables (set in `.env`):

| Variable | Description | Default |
|----------|-------------|---------|
| `LLM_PROVIDER` | LLM provider | `openrouter` |
| `OPENROUTER_API_KEY` | OpenRouter API key | - |
| `OPENROUTER_MODEL` | Model name | `openai/gpt-4o-mini` |
| `EMBEDDING_PROVIDER` | Embedding provider | `openai` |
| `OPENAI_API_KEY` | OpenAI API key | - |
| `OPENAI_EMBEDDING_MODEL` | Embedding model | `text-embedding-3-small` |
| `QDRANT_URL` | Qdrant endpoint | `http://qdrant:6333` |
| `STORAGE_BACKEND` | `local` or `s3` | `local` |

## AWS Deployment

```bash
cd terraform
terraform init
terraform plan -var="environment=prod"
terraform apply -var="environment=prod"
```

Then push images to ECR and update ECS services.

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app
│   │   ├── config.py         # Settings
│   │   ├── models/           # Pydantic schemas
│   │   ├── routers/          # API routes
│   │   └── services/         # Business logic
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx           # Main component
│   │   ├── components/       # UI components
│   │   ├── lib/api.ts        # API client
│   │   └── types/            # TypeScript types
│   ├── Dockerfile
│   └── nginx.conf
├── terraform/                # AWS IaC
├── docker-compose.yml
└── .env.example
```
