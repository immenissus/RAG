#!/usr/bin/env python3
"""Debug script to check connectivity and accessibility of all API services."""

import asyncio
import json
import os
import sys
import time

# Load .env manually to avoid needing python-dotenv in the system
def load_env(path=".env"):
    env = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, value = line.partition("=")
                    val = value.strip()
                    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                        val = val[1:-1]
                    env[key.strip()] = val
    return env

BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"


def ok(msg):
    print(f"  {GREEN}✓{RESET} {msg}")


def fail(msg, detail=""):
    print(f"  {RED}✗{RESET} {msg}")
    if detail:
        print(f"    {detail}")


def warn(msg):
    print(f"  {YELLOW}⚠{RESET} {msg}")


def section(title):
    print(f"\n{BOLD}{'─' * 50}")
    print(f"  {title}")
    print(f"{'─' * 50}{RESET}")


async def check_openrouter(env):
    """Test OpenRouter LLM API key."""
    section("1. OpenRouter (LLM)")

    api_key = env.get("OPENROUTER_API_KEY", "")
    model = env.get("OPENROUTER_MODEL", "openrouter/free")

    if not api_key:
        fail("OPENROUTER_API_KEY is not set")
        return

    ok(f"API key present: {api_key[:12]}...{api_key[-4:]}")
    ok(f"Model: {model}")

    try:
        import openai

        client = openai.AsyncOpenAI(
            api_key=api_key, base_url="https://openrouter.ai/api/v1"
        )
        start = time.time()
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with only: OK"}],
            max_tokens=5,
        )
        elapsed = time.time() - start
        content = resp.choices[0].message.content
        if content:
            ok(f"Chat completion works ({elapsed:.2f}s) — response: \"{content.strip()}\"")
        else:
            ok(f"Chat completion works ({elapsed:.2f}s) — empty response (model may have used a different finish reason)")
    except Exception as e:
        fail(f"Chat completion failed: {type(e).__name__}: {e}")


async def check_gemini_embeddings(env):
    """Test Gemini Embeddings API."""
    section("2. Gemini (Embeddings)")

    api_key = env.get("OPENAI_API_KEY", "")
    model = env.get("OPENAI_EMBEDDING_MODEL", "gemini-embedding-001")
    provider = env.get("EMBEDDING_PROVIDER", "openai")

    if not api_key:
        fail("OPENAI_API_KEY (Gemini key) is not set")
        return

    ok(f"API key present: {api_key[:12]}...{api_key[-4:]}")
    ok(f"Model: {model}")
    ok(f"Provider configured: {provider}")

    if provider != "gemini":
        warn(f"EMBEDDING_PROVIDER is '{provider}', not 'gemini' — using default OpenAI endpoint")
        return

    try:
        import openai

        client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        )
        start = time.time()
        resp = await client.embeddings.create(
            model=model,
            input=["test document for embedding"],
        )
        elapsed = time.time() - start
        dim = len(resp.data[0].embedding)
        ok(f"Embedding works ({elapsed:.2f}s) — dimension: {dim}")

        expected_dim = int(env.get("EMBEDDING_DIM", "768"))
        if dim != expected_dim:
            warn(
                f"Dimension mismatch: API returned {dim}, "
                f"but EMBEDDING_DIM={expected_dim}. "
                f"Update EMBEDDING_DIM={dim} in .env"
            )
        else:
            ok(f"Dimension matches EMBEDDING_DIM={expected_dim}")
    except Exception as e:
        fail(f"Embedding failed: {type(e).__name__}: {e}")


async def check_qdrant(env):
    """Test Qdrant vector database."""
    section("3. Qdrant (Vector DB)")

    url = env.get("QDRANT_URL", "http://qdrant:6333")
    api_key = env.get("QDRANT_API_KEY", "")
    collection = env.get("QDRANT_COLLECTION", "pdf_chunks")

    ok(f"URL: {url}")
    ok(f"Collection: {collection}")
    if api_key:
        ok(f"API key present: {api_key[:20]}...")
    else:
        warn("No QDRANT_API_KEY set")

    try:
        import httpx

        start = time.time()
        headers = {}
        if api_key:
            headers["api-key"] = api_key

        async with httpx.AsyncClient(timeout=10.0) as client:
            # Health check
            r = await client.get(f"{url}/healthz", headers=headers)
            elapsed = time.time() - start
            if r.status_code == 200:
                ok(f"Health check passed ({elapsed:.2f}s)")
            else:
                fail(f"Health check returned status {r.status_code}")
                return

            # Collection check
            r = await client.get(
                f"{url}/collections/{collection}", headers=headers
            )
            if r.status_code == 200:
                data = r.json().get("result", {})
                vector_size = data.get("config", {}).get("params", {}).get(
                    "vectors", {}
                ).get("size", "unknown")
                points = data.get("points_count", 0)
                ok(f"Collection exists — vectors size: {vector_size}, points: {points}")

                expected_dim = int(env.get("EMBEDDING_DIM", "768"))
                if vector_size != expected_dim:
                    warn(
                        f"Vector size mismatch: collection has {vector_size}, "
                        f"but EMBEDDING_DIM={expected_dim}. "
                        f"You may need to recreate the collection."
                    )
            elif r.status_code == 404:
                warn(
                    f"Collection '{collection}' does not exist — "
                    f"will be created on first document upload"
                )
            else:
                fail(f"Collection check failed: status {r.status_code}")
    except ImportError:
        fail("httpx not installed — run: pip install httpx")
    except Exception as e:
        fail(f"Qdrant connection failed: {type(e).__name__}: {e}")


async def check_backend(env):
    """Test backend health endpoint."""
    section("4. Backend (FastAPI)")

    backend_url = env.get("BACKEND_URL", "http://localhost:8000")

    ok(f"Backend URL: {backend_url}")

    try:
        import httpx

        start = time.time()
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{backend_url}/health")
            elapsed = time.time() - start
            if r.status_code == 200:
                ok(f"Health endpoint responding ({elapsed:.2f}s)")
            else:
                warn(f"Health endpoint returned status {r.status_code}")
    except httpx.ConnectError:
        warn("Backend is not reachable (may not be running locally)")
    except ImportError:
        fail("httpx not installed — run: pip install httpx")
    except Exception as e:
        warn(f"Backend check failed: {type(e).__name__}: {e}")


def check_env_config(env):
    """Report environment configuration."""
    section("5. Environment Configuration")

    checks = [
        ("LLM_PROVIDER", "openrouter"),
        ("OPENROUTER_API_KEY", ""),
        ("OPENROUTER_MODEL", "openrouter/free"),
        ("EMBEDDING_PROVIDER", "openai"),
        ("OPENAI_API_KEY", ""),
        ("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        ("EMBEDDING_DIM", "768"),
        ("QDRANT_URL", "http://qdrant:6333"),
        ("QDRANT_COLLECTION", "pdf_chunks"),
    ]

    for key, default in checks:
        value = env.get(key, "")
        if value:
            if "KEY" in key or "SECRET" in key:
                ok(f"{key} = {value[:8]}...{value[-4:]}")
            else:
                ok(f"{key} = {value}")
        else:
            warn(f"{key} not set (default: {default})")

    # Validate provider consistency
    provider = env.get("EMBEDDING_PROVIDER", "openai")
    if provider == "gemini":
        if "generativelanguage.googleapis.com" not in env.get("OPENAI_API_KEY", ""):
            # Not a real check, but Gemini keys start with AIza
            key = env.get("OPENAI_API_KEY", "")
            if key.startswith("AIza"):
                ok("Gemini API key format looks valid (starts with AIza)")
            else:
                warn(f"Gemini provider selected but API key doesn't look like a Gemini key")


def check_docker(env):
    """Check if Docker services are configured."""
    section("6. Docker Configuration")

    compose_files = ["docker-compose.yml", "docker-compose.dev.yml"]
    for f in compose_files:
        if os.path.exists(f):
            ok(f"{f} present")
        else:
            warn(f"{f} not found")

    # Check if the backend runs in Docker
    backend_url = env.get("BACKEND_URL", "http://localhost:8000")
    if "localhost" in backend_url or "127.0.0.1" in backend_url:
        warn(
            "BACKEND_URL points to localhost. If running in Docker, "
            "use the container name (e.g., 'http://backend:8000')"
        )


async def main():
    print(f"\n{BOLD}{'═' * 50}")
    print(f"  RAG API Debug Script")
    print(f"{'═' * 50}{RESET}")

    env = load_env()

    if not env:
        fail("No .env file found in current directory")
        sys.exit(1)

    check_env_config(env)
    check_docker(env)
    await check_qdrant(env)
    await check_gemini_embeddings(env)
    await check_openrouter(env)
    await check_backend(env)

    print(f"\n{BOLD}{'═' * 50}")
    print(f"  Done")
    print(f"{'═' * 50}{RESET}\n")


if __name__ == "__main__":
    asyncio.run(main())
