"""NLI scorer — load cross-encoder on startup, score (source, output) pairs for entailment."""

from __future__ import annotations

from typing import Optional

import numpy as np
from sentence_transformers import CrossEncoder

from app.config import get_settings

_model: Optional[CrossEncoder] = None


def _get_model() -> CrossEncoder:
    global _model
    if _model is None:
        settings = get_settings()
        _model = CrossEncoder(
            settings.nli_model_name,
            max_length=512,
        )
    return _model


def score_pairs(source_texts: list[str], output_texts: list[str]) -> list[float]:
    """
    Score entailment of each (source, output) pair.

    Uses cross-encoder/nli-deberta-v3-base. Returns a list of entailment scores
    in [0, 1] range. Higher = output is entailed by (consistent with) source.

    Args:
        source_texts: Verified source bullet texts
        output_texts: Candidate output bullet texts

    Returns:
        List of entailment scores, one per pair. Order matches input.
    """
    if len(source_texts) != len(output_texts):
        raise ValueError("source_texts and output_texts must have same length")

    if not source_texts:
        return []

    model = _get_model()
    pairs = [(s, o) for s, o in zip(source_texts, output_texts)]

    # CrossEncoder.predict returns logits: (n_pairs,) for binary or (n_pairs, 3) for 3-way NLI
    # nli-deberta-v3-base is 3-way: [contradiction, neutral, entailment]
    raw_scores = model.predict(pairs)

    scores_arr = np.array(raw_scores)
    if scores_arr.ndim == 2 and scores_arr.shape[1] == 3:
        # Softmax and take entailment class (index 2)
        exp_scores = np.exp(scores_arr - scores_arr.max(axis=1, keepdims=True))
        probs = exp_scores / exp_scores.sum(axis=1, keepdims=True)
        entailment_scores = probs[:, 2]
    else:
        # Single score per pair (e.g. entailment logit) — sigmoid to [0,1]
        entailment_scores = 1 / (1 + np.exp(-scores_arr.flatten()))

    return [float(s) for s in entailment_scores]
