"""Identity decision: matched / unknown / uncertain. No default thresholds on purpose."""
from dataclasses import dataclass

import numpy as np

MATCHED = "matched"
UNKNOWN = "unknown"
UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class RecognitionResult:
    """Outcome of one recognition. worker_id is set ONLY when outcome is matched."""

    outcome: str
    worker_id: str | None
    score: float | None
    runner_up_score: float | None


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        raise ValueError("zero-length embedding")
    return float(np.dot(a, b) / denom)


def recognize(
    embedding,
    gallery,
    match_threshold: float,
    unknown_threshold: float,
    margin: float,
) -> RecognitionResult:
    """Compare one embedding with a gallery of (worker_id, embedding) pairs.

    Per worker the best template score counts.
    - best < unknown_threshold                      -> unknown
    - best >= match_threshold and ahead of the next
      worker by >= margin (or only one worker)      -> matched
    - everything else                               -> uncertain
    All templates must come from the same model as `embedding`.
    """
    if unknown_threshold > match_threshold:
        raise ValueError("unknown_threshold must not exceed match_threshold")
    if margin < 0:
        raise ValueError("margin must not be negative")

    query = np.asarray(embedding, dtype=np.float32).ravel()
    best_per_worker: dict[str, float] = {}
    for worker_id, template in gallery:
        template = np.asarray(template, dtype=np.float32).ravel()
        if template.size != query.size:
            raise ValueError(
                f"embedding size {query.size} does not match template size {template.size}"
            )
        score = _cosine(query, template)
        if worker_id not in best_per_worker or score > best_per_worker[worker_id]:
            best_per_worker[worker_id] = score

    if not best_per_worker:
        return RecognitionResult(UNKNOWN, None, None, None)

    ranked = sorted(best_per_worker.items(), key=lambda item: item[1], reverse=True)
    best_id, best_score = ranked[0]
    runner_up = ranked[1][1] if len(ranked) > 1 else None

    if best_score < unknown_threshold:
        return RecognitionResult(UNKNOWN, None, best_score, runner_up)
    clear_lead = runner_up is None or (best_score - runner_up) >= margin
    if best_score >= match_threshold and clear_lead:
        return RecognitionResult(MATCHED, best_id, best_score, runner_up)
    return RecognitionResult(UNCERTAIN, None, best_score, runner_up)
