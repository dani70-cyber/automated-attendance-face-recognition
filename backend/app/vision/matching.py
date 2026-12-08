"""Matching and open-set decision (docs/design/06, section 4).
Scores are cosine SIMILARITIES, not probabilities. There is deliberately no default threshold:
it must come from validation data. A face is never forced onto the nearest identity."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Decision:
    status: str                  # "matched" | "unknown" | "uncertain"
    student_id: str | None       # set for "matched"; for "uncertain" it is the best candidate, to be reviewed
    score: float | None          # best similarity, None when the gallery is empty
    second_score: float | None   # best similarity of a different student
    reason: str = ""


def student_scores(probe: np.ndarray, gallery: dict[str, np.ndarray], strategy: str = "max") -> dict[str, float]:
    """gallery: student_id -> matrix (n_templates, dim) of unit vectors. strategy: 'max' or 'mean'
    ('mean' compares against the normalised average template)."""
    out = {}
    for sid, mat in gallery.items():
        mat = np.atleast_2d(mat)
        if strategy == "max":
            out[sid] = float(np.max(mat @ probe))
        elif strategy == "mean":
            avg = mat.mean(axis=0)
            out[sid] = float(avg @ probe / np.linalg.norm(avg))
        else:
            raise ValueError(f"unknown strategy: {strategy}")
    return out


def decide(scores: dict[str, float], threshold: float, margin: float = 0.0, review_band: float = 0.0) -> Decision:
    """unknown: best below threshold. uncertain: best only just above threshold (review_band) or too close
    to the runner-up (margin). matched: otherwise. margin and review_band 0 switch those rules off."""
    if not scores:
        return Decision("unknown", None, None, None, "empty_gallery")
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_id, best = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else None
    if best < threshold:
        return Decision("unknown", None, best, second, "below_threshold")
    if second is not None and margin > 0 and best - second < margin:
        return Decision("uncertain", best_id, best, second, "ambiguous")
    if review_band > 0 and best < threshold + review_band:
        return Decision("uncertain", best_id, best, second, "in_review_band")
    return Decision("matched", best_id, best, second)
