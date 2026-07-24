import litellm

from app.config import settings

litellm.api_key = settings.openai_api_key


async def embed_texts(texts: list[str]) -> list[list[float]]:
    response = await litellm.aembeddings(
        model=settings.embedding_model,
        input=texts,
    )
    return [item["embedding"] for item in response.data]


async def embed_query(text: str) -> list[float]:
    results = await embed_texts([text])
    return results[0]
