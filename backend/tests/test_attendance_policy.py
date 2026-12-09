import numpy as np
import pytest

from app.attendance.policy import Observation, evaluate

A, B, X = np.eye(3, dtype=np.float32)
GALLERY = {"a": np.array([A]), "b": np.array([B])}


def seq(front=A, turned=None, offset=0.5, n=4):
    return [Observation(1, 0.0, front) for _ in range(n)] + [Observation(1, offset, turned)]


def run(frames, direction="left"):
    return evaluate(frames, direction, GALLERY, threshold=0.394838)


def test_live_known_student_is_marked():
    out = run(seq())
    assert (out.action, out.student_id) == ("mark", "a")


def test_right_turn_is_marked():
    assert run(seq(offset=-0.5), "right").action == "mark"


@pytest.mark.parametrize("frames, reason", [
    (seq(offset=-0.5), "wrong_direction"),
    (seq(offset=0.0), "no_turn"),
    (seq(front=X), "unknown"),
    (seq(n=3), "bad_frame_count"),
    (seq(n=60), "bad_frame_count"),
    (seq() + [Observation(2, 0.0, A)], "multiple_faces"),
    ([Observation(0)] + seq(), "face_lost"),
    (seq(front=None), "not_enough_frontal_frames"),
])
def test_rejected(frames, reason):
    out = run(frames)
    assert (out.action, out.reason, out.student_id) == ("reject", reason, None)


def test_other_student_turning_goes_to_review():
    assert run(seq(turned=B)).reason == "identity_conflict"


def test_weak_majority_goes_to_review():
    frames = [Observation(1, 0.0, e) for e in (A, A, X, X)] + [Observation(1, 0.5)]
    out = run(frames)
    assert (out.action, out.reason) == ("review", "no_majority")


def test_empty_gallery_never_marks():
    assert evaluate(seq(), "left", {}, 0.394838).action == "reject"
