"""
Embedding generation for semantic memory search.
"""
from typing import List

from litellm import embedding

from kokoro.config.memory import EMBEDDING_MODEL


def generate_embedding(text: str) -> List[float]:
    """Generate an embedding vector for the given text."""
    response = embedding(model=EMBEDDING_MODEL, input=[text])
    return response["data"][0]["embedding"]


def generate_embeddings(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for multiple texts in batch."""
    if not texts:
        return []

    response = embedding(model=EMBEDDING_MODEL, input=texts)

    # Sort by index to ensure correct ordering
    sorted_data = sorted(response["data"], key=lambda x: x["index"])
    return [item["embedding"] for item in sorted_data]
