"""Shared sentence-transformers encoder.

Both the triage classifier and retrieval use the same model; loading it once keeps a single
copy of the weights in memory in the API process.
"""

from functools import lru_cache

import numpy as np

from support_agent.settings import get_settings

# bge models are trained with this instruction prefix on the query side only. Kept because it
# is the model's documented interface, but measured rather than assumed: removing it left
# Recall@5 unchanged at 0.363 (dense) and moved hybrid from 0.435 to 0.411, well inside this
# evaluation set's noise. It is documented usage that costs nothing, not a proven win.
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
