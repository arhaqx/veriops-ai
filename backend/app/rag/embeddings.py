"""Embedding provider: uses Google Gemini Embeddings when API key is present,
with a deterministic local n-gram hash projection fallback for offline/demo runs.
"""

import hashlib
import math
import re
from google import genai
from google.genai import types

from app.config import settings


def _local_deterministic_embedding(text: str, dims: int = 768) -> list[float]:
    """Deterministic bag-of-words + character trigram hashed embedding (L2-normalized).
    Allows pgvector cosine retrieval to work meaningfully without external API calls.
    """
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    features: list[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.5))
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                features.append((f"c:{tok[i:i+3]}", 0.5))
    for i in range(len(tokens) - 1):
        features.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.2))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        h = int.from_bytes(digest, "little")
        idx = h % dims
        sign = 1.0 if ((h >> 16) & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> tuple[list[list[float]], str]:
    """Return (embeddings, mode) where mode is 'gemini' or 'local-hash'."""
    dims = settings.embedding_dimensions
    if settings.has_gemini_key:
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            response = client.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=texts,
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=dims,
                ),
            )
            vectors = [list(e.values) for e in response.embeddings]
            return vectors, "gemini"
        except Exception as exc:
            print(f"[Embeddings] Gemini embed failed ({exc}); falling back to local-hash.")

    return [_local_deterministic_embedding(t, dims=dims) for t in texts], "local-hash"


def embed_query(query: str) -> tuple[list[float], str]:
    vectors, mode = embed_texts([query], task_type="RETRIEVAL_QUERY")
    return vectors[0], mode
