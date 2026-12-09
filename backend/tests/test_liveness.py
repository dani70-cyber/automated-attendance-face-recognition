import numpy as np
import pytest

from app.vision.liveness import head_offset, judge


def face(nose_x, roll=0.0):
    pts = np.array([[-30, 0], [30, 0], [nose_x, 30]], float)  # right eye, left eye, nose
    c, s = np.cos(roll), np.sin(roll)
    return pts @ np.array([[c, s], [-s, c]])


def test_offset_sign_and_roll_invariance():
    assert head_offset(*face(0)) == pytest.approx(0)
    assert head_offset(*face(24)) == pytest.approx(0.4)
    assert head_offset(*face(24, roll=0.4)) == pytest.approx(0.4)


def test_turn_in_requested_direction_passes():
    assert judge([0, 0.02, 0.2, 0.45], "left") == (True, "turned")
    assert judge([0, -0.2, -0.45], "right") == (True, "turned")


def test_flat_photo_and_wrong_direction_fail():
    assert judge([0, 0.05, -0.08, 0.03] , "left") == (False, "no_turn")
    assert judge([0, -0.45, 0, 0.45], "left") == (False, "wrong_direction")


def test_must_start_facing_camera():
    assert judge([0.45, 0.5, 0.5], "left") == (False, "no_frontal_start")


def test_missing_faces_fail():
    assert judge([None, None, 0, 0.45], "left") == (True, "turned")
    assert judge([0, None, None, None, 0.45], "left") == (False, "face_lost")
    assert judge([None, None], "left") == (False, "no_frontal_start")


def test_bad_direction_raises():
    with pytest.raises(ValueError):
        judge([0], "up")
