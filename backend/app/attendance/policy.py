"""Attendance decision for one bounded frame sequence (docs/design/06, sections 7 and 8).

Pure logic: no database, camera or models. Identity and liveness are judged on the same frames.
Anything doubtful never marks attendance. A fast face swap between frames is not fully prevented.
"""
from collections import Counter
from dataclasses import dataclass

import numpy as np

from ..vision import liveness, matching

MIN_FRAMES = 5
MAX_FRAMES = 60
MIN_IDENTITY_FRAMES = 3   # PROVISIONAL: usable frontal frames needed
MIN_TEXTURE_FRAMES = 3    # PROVISIONAL: frames that need a texture value (PAD strategy A)


@dataclass(frozen=True)
class Observation:
    n_faces: int
    offset: float | None = None           # head offset from landmarks
    embedding: np.ndarray | None = None   # None when quality checks failed
    texture: float | None = None          # hf_ratio of the face patch; None when it could not be measured


@dataclass(frozen=True)
class Outcome:
    action: str                    # "mark" | "review" | "reject"
    reason: str
    student_id: str | None = None
    score: float | None = None     # similarity, not a probability


def evaluate(frames, direction: str, gallery: dict, threshold: float, texture_min: float) -> Outcome:
    """Fail closed: head-turn (PAD B) AND texture (PAD A) must both pass before identity is looked at."""
    if not MIN_FRAMES <= len(frames) <= MAX_FRAMES:
        return Outcome("reject", "bad_frame_count")
    if any(f.n_faces > 1 for f in frames):
        return Outcome("reject", "multiple_faces")
    # Stricter than the liveness evaluation: a gap is where a photo and a person could be swapped
    if any(f.n_faces == 0 or f.offset is None for f in frames):
        return Outcome("reject", "face_lost")

    passed, why = liveness.judge([f.offset for f in frames], direction)
    if not passed:
        return Outcome("reject", why)

    textures = [f.texture for f in frames if f.texture is not None]
    if len(textures) < MIN_TEXTURE_FRAMES:
        return Outcome("reject", "texture_unavailable")
    if float(np.median(textures)) < texture_min:   # same statistic as the evaluation: median over frames
        return Outcome("reject", "texture_fail")

    decisions = [
        (f, matching.decide(matching.student_scores(f.embedding, gallery, "max"), threshold))
        for f in frames if f.embedding is not None
    ]
    # Any frame (turned ones too) that matches a second student is a conflict
    matched_ids = {d.student_id for _, d in decisions if d.status == "matched"}
    if len(matched_ids) > 1:
        return Outcome("review", "identity_conflict")

    frontal = [d for f, d in decisions if abs(f.offset) <= liveness.FRONTAL]
    if len(frontal) < MIN_IDENTITY_FRAMES:
        return Outcome("reject", "not_enough_frontal_frames")

    votes = Counter(d.student_id for d in frontal if d.status == "matched")
    if not votes:
        return Outcome("reject", "unknown")
    student_id, count = votes.most_common(1)[0]
    score = float(np.median([d.score for d in frontal if d.student_id == student_id]))
    if count * 2 <= len(frontal):
        return Outcome("review", "no_majority", student_id, score)
    return Outcome("mark", "ok", student_id, score)
