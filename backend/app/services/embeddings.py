import openai

from app.config import settings

_client: openai.AsyncOpenAI | None = None


_PROVIDER_BASE_URLS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}


def _get_client() -> openai.AsyncOpenAI:
    global _client
    if _client is None:
        api_key = settings.openai_api_key
        base_url = _PROVIDER_BASE_URLS.get(settings.embedding_provider)
        _client = openai.AsyncOpenAI(api_key=api_key, base_url=base_url)
    return _client


async def embed_texts(texts: list[str]) -> list[list[float]]:
    client = _get_client()
    response = await client.embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
    )
    return [item.embedding for item in response.data]


async def embed_query(text: str) -> list[float]:
    results = await embed_texts([text])
    return results[0]
