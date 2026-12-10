import base64
import io

import cv2
import numpy as np
import pytest

from app.attendance.policy import Observation
from app.db import get_db
from app.vision.engine import FaceResult, ProcessResult
from test_directory import admin, app, new_course, new_session, new_student, other, teacher  # noqa: F401

VEC = np.eye(128, dtype=np.float32)[0]


class FakeEngine:
    model_version = "yunet-8f2383e4dd3c+sface-0ba9fbfa01b5"

    def analyse(self, img):
        return ProcessResult("ok", 1, FaceResult((0, 0, 100, 100), 1.0, embedding=VEC))


class FakeRecognizer:
    engine = FakeEngine()

    def observe(self, img):      # pixel brightness stands in for head position
        v = img.mean()
        return Observation(1, 0.0 if v < 50 else 0.5 if v < 150 else -0.5, VEC, 0.02)


def jpg(v):
    return io.BytesIO(cv2.imencode(".jpg", np.full((8, 8, 3), v, np.uint8))[1].tobytes())


@pytest.fixture
def ready(app, admin, teacher, monkeypatch):
    monkeypatch.setenv("TEMPLATE_KEY", base64.b64encode(bytes(32)).decode())
    app.extensions["recognizer"] = FakeRecognizer()
    student = new_student(admin)
    assert admin.client.post(f"/api/students/{student}/enrollment", headers=admin.h,
                             data={"frames": [(jpg(0), "a.jpg")]}).status_code == 409   # no consent yet
    with app.app_context():
        get_db().execute("INSERT INTO consents (student_id, consent_version, status, consented_at) "
                         "VALUES (?, 'v1', 'granted', '2026-12-01T00:00:00Z')", (student,))
        get_db().commit()
    res = admin.client.post(f"/api/students/{student}/enrollment", headers=admin.h,
                            data={"frames": [(jpg(0), f"{i}.jpg") for i in range(3)]})
    assert res.status_code == 201
    new_session(teacher, new_course(admin))
    assert teacher.patch("/api/class-sessions/1", {"status": "open"}).status_code == 200


def send(who, challenge_id, direction):
    turned = 100 if direction == "left" else 200
    frames = [(jpg(v), f"{i}.jpg") for i, v in enumerate([0] * 4 + [turned])]
    return who.client.post("/api/class-sessions/1/attendance", headers=who.h,
                           data={"challenge_id": challenge_id, "frames": frames})


def start(who):
    return who.post("/api/class-sessions/1/challenge").get_json()


def test_mark_once_and_challenge_single_use(ready, teacher):
    c = start(teacher)
    assert send(teacher, c["challenge_id"], c["direction"]).status_code == 201
    assert send(teacher, c["challenge_id"], c["direction"]).status_code == 400
    c = start(teacher)
    assert send(teacher, c["challenge_id"], c["direction"]).status_code == 409


def test_wrong_turn_is_not_marked(ready, app, teacher):
    c = start(teacher)
    res = send(teacher, c["challenge_id"], "right" if c["direction"] == "left" else "left")
    assert res.get_json()["result"] == "reject"
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM attendance_records").fetchone()[0] == 0


def test_other_teacher_and_closed_session_blocked(ready, teacher, other):
    assert other.post("/api/class-sessions/1/challenge").status_code == 403
    teacher.patch("/api/class-sessions/1", {"status": "closed"})
    assert teacher.post("/api/class-sessions/1/challenge").status_code == 409


def test_low_texture_is_not_marked(ready, app, teacher):
    app.config["TEXTURE_MIN_HF_RATIO"] = 0.5          # fake frames have 0.02, so this is a flat/blurred face
    c = start(teacher)
    res = send(teacher, c["challenge_id"], c["direction"])
    assert (res.get_json()["result"], res.get_json()["reason"]) == ("reject", "texture_fail")
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM attendance_records").fetchone()[0] == 0
