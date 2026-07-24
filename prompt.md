# PDF RAG Chat — Production Hardening & AWS Deployment Spec

Goal: turn the existing app into something that would survive a real code review — async ingestion, least-privilege IAM, cost controls, and infra you can actually redeploy from scratch.

---

## 1. New architecture

```mermaid
flowchart TB
    subgraph Client
      FE[React SPA]
    end
    FE -->|JWT| ALB[ALB]
    ALB --> ECS[ECS Fargate: FastAPI API]
    ECS -->|read/write| RDS[(RDS Postgres: users/doc metadata)]
    ECS -->|presigned URL| S3[(S3: raw PDFs)]
    S3 -->|ObjectCreated event| SQS[SQS queue]
    SQS --> LAM[Lambda: ingestion worker\npymupdf4llm + chunk + embed]
    LAM -->|upsert| QD[(Qdrant on ECS+EFS, or Qdrant Cloud)]
    LAM -->|update status| RDS
    LAM -.failed.-> DLQ[SQS DLQ]
    ECS -->|retrieve| QD
    ECS -->|via LiteLLM| PROVIDERS{OpenAI / OpenRouter / Bedrock}
    ECS --> SECRETS[Secrets Manager: API keys, DB creds]
    ECS --> CW[CloudWatch: logs, metrics, alarms]
    LAM --> CW
```

Key change from v1: **upload is now async**. The API only issues a presigned S3 URL and creates a `documents` row with `status=processing`. S3's event notification triggers ingestion in Lambda. The frontend polls `GET /documents/{id}` (or subscribes via SSE) until `status=ready`. This is what fixes the timeout-class errors you were hitting.

---

## 2. Why Lambda *and* ECS (not one or the other)

- **ECS Fargate** hosts the FastAPI app itself: it needs to hold an SSE connection open for streaming chat, and API Gateway + Lambda handles streaming responses awkwardly. Long-lived containers are the right tool here.
- **Lambda** hosts the ingestion worker only: it's event-driven (S3 → SQS → Lambda), bursty, and stateless — a textbook Lambda use case. Package it as a **container image** (not a zip) because `pymupdf4llm` is too large for the zip + layers size limit.

---

## 3. New open source pieces (to reduce agent error surface)

| Need | Library | Why it helps |
|---|---|---|
| Unify OpenAI/OpenRouter/Bedrock behind one call | **LiteLLM** (`litellm`, github.com/BerriAI/litellm) | One function signature (`litellm.completion(model=...)`) for all three providers, built-in retries/fallbacks — replaces three hand-written client wrappers with one config |
| Lambda structured logging, tracing, idempotency | **AWS Lambda Powertools for Python** (github.com/aws-powertools/powertools-lambda-python) | Has a built-in `@idempotent` decorator (backed by DynamoDB) — directly prevents the "S3 retry causes duplicate ingestion" bug class |
| Terraform building blocks | **terraform-aws-modules** (registry.terraform.io/namespaces/terraform-aws-modules) — `vpc`, `ecs`, `alb`, `s3-bucket`, `iam`, `lambda`, `rds` | Community-maintained, thousands of production users, encodes AWS best practices (e.g. least-privilege defaults) so the agent isn't hand-writing IAM policy JSON from scratch |
| Structured JSON logs from FastAPI | **python-json-logger** | Makes CloudWatch Logs Insights queries actually usable |
| Rate limiting | **slowapi** (unchanged from v1) | Per-user request caps → direct cost control |

---

## 4. IAM — explicit roles (no wildcards, ever)

| Role | Attached to | Permissions |
|---|---|---|
| `ecs-task-role` | FastAPI container | `s3:PutObject`/`GetObject` scoped to the specific bucket ARN + prefix; `secretsmanager:GetSecretValue` scoped to named secret ARNs; `bedrock:InvokeModel` scoped to the specific model ARNs in use; `rds-db:connect` if using IAM DB auth |
| `ecs-execution-role` | ECS agent (pulls image, writes logs) | `ecr:GetDownloadUrlForLayer`, `logs:CreateLogStream`/`PutLogEvents` — standard AWS-managed `AmazonECSTaskExecutionRolePolicy`, nothing more |
| `lambda-ingestion-role` | Ingestion Lambda | `s3:GetObject` on the upload bucket only; `sqs:ReceiveMessage`/`DeleteMessage` on its queue; `secretsmanager:GetSecretValue` for the OpenAI key; write access to the Qdrant endpoint (network-level via SG, not IAM); CloudWatch logs |
| `terraform-deploy-role` | CI/CD only, never a running service | Broad but still scoped to the app's resource prefix/tags, used only at `terraform apply` time, never assumed by application code |

Rule of thumb: **every role gets its own policy, scoped to specific resource ARNs, never `Resource: "*"` and never `Action: "*"`.**

---

## 5. Explicit rules for the coding agent — common mistakes to avoid

Give these to the agent verbatim; they're the failure modes most likely to bite on this exact stack:

```
IAM
- Never use "Resource": "*" or "Action": "*" in any IAM policy. Every permission must
  name the specific ARN it applies to.
- Never attach AdministratorAccess, PowerUserAccess, or any AWS-managed "FullAccess"
  policy to an application role. Only the one-off CI/CD deploy role may be broader,
  and even that should be scoped by resource tag/prefix.
- Create one role per service (ECS task, ECS execution, Lambda) — do not reuse a
  single role across services.

Secrets
- Never put API keys, DB passwords, or JWT secrets in Dockerfiles, docker-compose.yml,
  Terraform variable defaults, or anything committed to git. All secrets live in AWS
  Secrets Manager and are injected at runtime via the ECS task definition's
  `secrets` block or Lambda environment variable encrypted with a customer KMS key.

Ingestion / idempotency
- S3 event notifications can deliver the same event more than once. The ingestion
  Lambda MUST be idempotent — use Powertools' @idempotent decorator or check the
  document's status in RDS before processing (skip if already "ready" or "processing").
- Failed ingestion messages must go to a dead-letter queue after a bounded number of
  retries (3), not retry forever.
- Never do PDF parsing + embedding synchronously inside the FastAPI upload endpoint.
  The endpoint's only job is: validate the file, issue a presigned S3 URL or accept
  the upload, write a `processing` row to Postgres, and return immediately.

Qdrant
- Check whether the collection exists before creating it on every service startup —
  do not call create_collection unconditionally, it will error or silently reset
  on redeploys.
- Hard-fail startup if the embedding model's vector dimension doesn't match the
  Qdrant collection's configured dimension — don't let a provider/model change
  silently produce garbage retrieval.

Streaming
- SSE responses will be buffered and appear to "hang" unless you explicitly disable
  buffering: set `X-Accel-Buffering: no` on the response and confirm the ALB target
  group idle timeout is raised above the default 60s for long chat responses.

Bedrock
- Model access must be explicitly requested/enabled per-model in the Bedrock console
  for the target AWS account+region before InvokeModel will work — a fresh
  AccessDeniedException on a "correct" IAM policy usually means this, not a
  permissions bug. Don't assume it's an IAM misconfiguration and start widening
  policies; check model access first.
- Not all models are available in all regions — verify availability before wiring
  the region into Terraform variables.

Terraform
- Use a remote backend (S3 + DynamoDB lock table) from the first commit — never
  local .tfstate, and never commit .tfstate to git.
- Pin provider and module versions explicitly (no unpinned `~>` ranges wider than
  a minor version) so the agent's apply is reproducible.
- Separate state per environment (dev/prod) via workspaces or separate backend
  keys — never share one state file across environments.

Networking/CORS
- Never set `allow_origins=["*"]` together with `allow_credentials=True`. Enumerate
  the actual frontend origin(s) explicitly.

Cost control
- Set explicit `max_tokens` on every LLM call.
- Apply the slowapi rate limit to /chat and /documents/upload before deploying
  publicly, not as an afterthought.
- Add a CloudWatch billing alarm at a small fixed USD threshold as a tripwire.

Logging
- Never log full request bodies, prompts, or API keys unredacted to CloudWatch.
  Redact Authorization headers and secret values in the logging middleware.
```

---

## 6. Prompt A — Backend hardening (run first, on the existing repo)

```
Refactor the existing FastAPI RAG backend for production readiness. Keep the existing
project structure (backend/app/{models,routers,services}) but make these changes:

1. Add authentication with fastapi-users (JWT strategy, async SQLAlchemy + PostgreSQL
   backend). All endpoints except /auth/* and /health require a valid JWT. Scope every
   document and chat query by owner_id.

2. Add a `documents` table in Postgres (id, owner_id, filename, s3_key, status
   [uploading|processing|ready|failed], page_count, created_at).

3. Make upload async:
   - POST /documents/presign returns a presigned S3 PUT URL and creates a `documents`
     row with status=uploading
   - POST /documents/{id}/complete is called by the frontend after the S3 upload
     finishes, flips status to "processing" (the actual parsing happens in a separate
     Lambda triggered by the S3 event — write that as a standalone
     backend/ingestion_lambda/ package with its own Dockerfile, using
     pymupdf4llm + langchain's RecursiveCharacterTextSplitter + OpenAI embeddings,
     using AWS Lambda Powertools' @idempotent decorator keyed on the S3 object key,
     and updating the documents row's status to "ready" or "failed" on completion)
   - GET /documents/{id} returns current status for polling

4. Replace the separate OpenAI/OpenRouter client code with LiteLLM
   (`litellm.completion(model=..., messages=...)`), configured via environment
   variables so the model string alone determines the provider (e.g.
   "openai/gpt-4o-mini", "openrouter/...", "bedrock/anthropic.claude-3-...").
   Keep the structured JSON citation output (response_format json_schema) working
   through LiteLLM.

5. Add slowapi rate limiting on /chat and /documents/presign.

6. Add structured JSON logging (python-json-logger), with an explicit redaction
   step for Authorization headers and any field named "api_key" before anything
   is logged.

7. Add a real /health endpoint that checks Postgres and Qdrant connectivity, not
   just returns 200 unconditionally — ECS health checks depend on this being accurate.

8. Add pytest coverage for the new auth-scoping logic and the idempotent ingestion
   path (mock S3 events, assert a duplicate event does not create a duplicate
   Qdrant upsert).

Follow every rule listed in the "common mistakes" section [paste section 5 above].
```

---

## 7. Prompt B — Terraform infrastructure (run second)

```
Write Terraform to deploy the RAG backend to AWS, using terraform-aws-modules
wherever a suitable module exists rather than hand-writing raw resources:

- terraform-aws-modules/vpc/aws — VPC with public + private subnets across 2 AZs
- terraform-aws-modules/ecs/aws + terraform-aws-modules/alb/aws — ECS Fargate
  cluster running the FastAPI container behind an ALB, target group health check
  hitting /health, idle timeout raised to 300s for SSE streaming
- terraform-aws-modules/rds/aws — Postgres, private subnet only, no public access
- terraform-aws-modules/s3-bucket/aws — bucket for PDF uploads, with event
  notification configured to publish to an SQS queue on ObjectCreated
- terraform-aws-modules/lambda/aws — ingestion Lambda, deployed as a container
  image (not zip, due to pymupdf4llm size), triggered by the SQS queue, with a
  dead-letter queue after 3 failed attempts
- terraform-aws-modules/iam/aws — one role per service as specified in the IAM
  table [paste section 4 above], zero wildcard resources or actions
- AWS Secrets Manager for: JWT signing secret, OpenAI key, OpenRouter key, RDS
  credentials — referenced by ARN in the ECS task definition's `secrets` block
  and the Lambda's environment configuration (KMS-encrypted)
- Bedrock: IAM policy statement granting bedrock:InvokeModel scoped to the specific
  model ARNs the app will use; do not enable this until model access has been
  manually confirmed in the console for this account+region
- CloudWatch: log groups for the ECS service and the Lambda with a 30-day retention,
  a dashboard with ECS CPU/memory/request count and Lambda invocation/error count,
  and a billing alarm at $20 as a cost tripwire
- Remote state: S3 backend + DynamoDB lock table, created in a small bootstrap
  module that's applied once, separately, before the main stack
- Separate .tfvars for dev and prod, pinned provider version (~> 5.0, exact minor)
  and pinned module versions

Follow every rule in the "common mistakes" section [paste section 5 above],
especially the IAM and remote-state rules. Output a short README.md in the
terraform/ folder documenting the two-step apply (bootstrap state backend, then
main stack) and which variables must be set before `terraform apply`.
```

---

## 8. Prompt C — CI/CD (optional, run third)

```
Add a GitHub Actions workflow (.github/workflows/deploy.yml) that, on push to main:
1. Runs backend pytest and frontend build as a required check
2. Builds and pushes the API image and the ingestion Lambda container image to ECR
3. Runs `terraform plan` on PRs (commented onto the PR via a plan-output action)
   and `terraform apply` only on merge to main, using the terraform-deploy-role
   assumed via GitHub's OIDC provider (no long-lived AWS access keys stored as
   GitHub secrets)
4. Forces a new ECS deployment after a successful image push

Use the official aws-actions/configure-aws-credentials action with OIDC, not
static IAM user keys.
```

---

## 9. Build order

1. Bootstrap Terraform state backend (S3 + DynamoDB) — one-time, by hand or a tiny separate `terraform apply`
2. Prompt A on the existing repo → confirm it still works locally via `docker compose up`
3. Prompt B → `terraform plan` and review every IAM policy by eye before `apply` (don't trust the agent's IAM output blindly — this is the one section worth reading line by line)
4. Confirm Bedrock model access is enabled in the console for your account/region before flipping `LLM_PROVIDER` to Bedrock
5. Prompt C for CI/CD
6. Smoke test: upload a PDF, confirm it flips to "ready", ask a question, confirm citations resolve, check CloudWatch shows a trace