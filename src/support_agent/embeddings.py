"""Shared sentence-transformers encoder.

Both the triage classifier and retrieval use the same model; loading it once keeps a single
copy of the weights in memory in the API process.
"""

from functools import lru_cache

import numpy as np

from support_agent.settings import get_settings

# bge models are trained with an instruction prefix on the query side only. Omitting it
# measurably costs retrieval quality, and applying it to documents costs quality too.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(get_settings().embed_model)


def encode_documents(texts: list[str], batch_size: int = 32) -> np.ndarray:
    return _model().encode(
        texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False
    )


def encode_query(text: str) -> np.ndarray:
    return _model().encode(
        [QUERY_PREFIX + text], normalize_embeddings=True, show_progress_bar=False
    )[0]
