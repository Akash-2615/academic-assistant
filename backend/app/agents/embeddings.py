"""
Local embedding model for the vector store.

FastEmbed runs all-MiniLM-L6-v2 through ONNX, so retrieval needs no API key
and works no matter which chat provider is selected - important because
Anthropic and Groq expose no embeddings endpoint. The model is downloaded
once on first use and cached under ~/.cache.
"""
from __future__ import annotations

from functools import lru_cache

EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
# Qdrant needs the vector size up front when creating a collection.
EMBED_DIMENSIONS = 384


@lru_cache(maxsize=1)
def get_embeddings():
    """Cached singleton - loading the ONNX model is expensive."""
    from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

    return FastEmbedEmbeddings(model_name=EMBED_MODEL)
