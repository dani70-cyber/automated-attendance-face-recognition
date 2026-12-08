"""M4 step A: template encryption, matching rules, quality rules, and consent-gated enrollment.
Enrollment tests use a fake engine, so they run without the ONNX models. The real-model test is
skipped when the models are not present."""
import base64
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from app import create_app
from app.db import get_db, init_db
from app.vision import crypto, enroll, matching
from app.vision.engine import FaceEngine, FaceResult, ProcessResult, QualityConfig, pick_central, quality_reasons

KEY = os.urandom(32)
MODELS = Path(__file__).resolve().parents[2] / "models"


def unit(*v):
    a = np.array(v, dtype=np.float32)
    return a / np.linalg.norm(a)


# ---------- crypto ----------
def test_encrypt_decrypt_roundtrip_and_nonce_is_fresh():
    v = unit(1, 2, 3, 4)
    c1, n1 = crypto.encrypt_embedding(KEY, v, "s1", "m1")
    c2, n2 = crypto.encrypt_embedding(KEY, v, "s1", "m1")
    assert len(n1) == 12 and n1 != n2 and c1 != c2
    assert c1 != v.tobytes()
    assert np.allclose(crypto.decrypt_embedding(KEY, c1, n1, "s1", "m1"), v)


@pytest.mark.parametrize("student,model,key", [("s2", "m1", KEY), ("s1", "m2", KEY), ("s1", "m1", os.urandom(32))])
def test_decrypt_fails_for_wrong_student_model_or_key(student, model, key):
    c, n = crypto.encrypt_embedding(KEY, unit(1, 0), "s1", "m1")
    with pytest.raises(crypto.TemplateDecryptError):
        crypto.decrypt_embedding(key, c, n, student, model)


def test_tampered_ciphertext_is_rejected():
    c, n = crypto.encrypt_embedding(KEY, unit(1, 0), "s1", "m1")
    with pytest.raises(crypto.TemplateDecryptError):
        crypto.decrypt_embedding(KEY, bytes([c[0] ^ 1]) + c[1:], n, "s1", "m1")


def test_key_loading_rules(monkeypatch):
    good = base64.b64encode(KEY).decode()
    assert crypto.load_key(good) == KEY
    monkeypatch.delenv(crypto.KEY_ENV, raising=False)
    for bad in ("", "not base64!!", base64.b64encode(b"short").decode()):
        with pytest.raises(crypto.TemplateKeyError):
            crypto.load_key(bad)


# ---------- matching ----------
G = {"a": np.vstack([unit(1, 0, 0), unit(0.9, 0.1, 0)]), "b": unit(0, 1, 0)[None, :]}


def test_scores_max_and_mean():
    probe = unit(1, 0, 0)
    assert matching.student_scores(probe, G)["a"] == pytest.approx(1.0)
    assert matching.student_scores(probe, G, "mean")["a"] < 1.0
    with pytest.raises(ValueError):
        matching.student_scores(probe, G, "median")


def test_decide_matched_unknown_uncertain_and_empty():
    assert matching.decide({"a": 0.8, "b": 0.1}, threshold=0.5).status == "matched"
    d = matching.decide({"a": 0.3, "b": 0.1}, threshold=0.5)
    assert d.status == "unknown" and d.student_id is None          # never forced onto the nearest identity
    d = matching.decide({"a": 0.60, "b": 0.58}, threshold=0.5, margin=0.05)
    assert d.status == "uncertain" and d.reason == "ambiguous"
    d = matching.decide({"a": 0.52}, threshold=0.5, review_band=0.05)
    assert d.status == "uncertain" and d.reason == "in_review_band"
    assert matching.decide({}, threshold=0.5).status == "unknown"


def test_threshold_has_no_default():
    with pytest.raises(TypeError):
        matching.decide({"a": 0.9})


# ---------- quality and central face ----------
def test_pick_central_prefers_face_nearest_the_centre():
    boxes = [(0, 0, 50, 50), (300, 200, 80, 80), (600, 400, 50, 50)]
    assert pick_central(boxes, (480, 640)) == 1


def test_quality_reasons():
    cfg = QualityConfig(min_face_px=60, min_blur=20.0)
    assert quality_reasons((100, 100, 80, 80), (480, 640), 50.0, cfg) == []
    assert quality_reasons((100, 100, 40, 80), (480, 640), 50.0, cfg) == ["too_small"]
    assert quality_reasons((-5, 100, 80, 80), (480, 640), 50.0, cfg) == ["cut_off"]
    assert quality_reasons((100, 100, 80, 80), (480, 640), 5.0, cfg) == ["blurry"]
    assert quality_reasons((100, 100, 80, 80), (480, 640), 5.0, QualityConfig()) == []   # blur check is off until measured


# ---------- enrollment (fake engine) ----------
class FakeEngine:
    model_version = "fake-v1"

    def __init__(self, results):
        self._results = list(results)

    def analyse(self, img):
        return self._results.pop(0)


def ok(vec):
    return ProcessResult("ok", 1, FaceResult((0, 0, 100, 100), 0.99, 50.0, vec))


def bad(reason="too_small"):
    return ProcessResult("rejected", 1, FaceResult((0, 0, 10, 10), 0.99, 50.0, None, [reason]))


@pytest.fixture
def ctx(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "t.db")})
    with app.app_context():
        init_db()
        db = get_db()
        db.execute("INSERT INTO students (id, student_code, display_name) VALUES ('s1', 'C1', 'Test')")
        db.execute("INSERT INTO students (id, student_code, display_name) VALUES ('s2', 'C2', 'Test2')")
        db.commit()
        yield db


def grant(db, sid, until="2099-01-01"):
    db.execute("INSERT INTO consents (student_id, consent_version, status, consented_at, retention_until) "
               "VALUES (?, 'v1', 'granted', '2026-12-01T00:00:00Z', ?)", (sid, until))
    db.commit()


def test_enrollment_needs_consent_and_stores_nothing_without_it(ctx):
    with pytest.raises(enroll.ConsentRequired):
        enroll.enroll_student("s1", [None] * 3, FakeEngine([ok(unit(1, 0))] * 3), KEY)
    assert ctx.execute("SELECT COUNT(*) FROM biometric_templates").fetchone()[0] == 0
    assert ctx.execute("SELECT outcome FROM audit_events WHERE action = 'enroll'").fetchone()[0] == "denied"


def test_enrollment_stores_only_encrypted_templates_and_reports_rejects(ctx):
    grant(ctx, "s1")
    eng = FakeEngine([ok(unit(1, 0)), bad(), ok(unit(0.9, 0.1)), ok(unit(0.8, 0.2))])
    out = enroll.enroll_student("s1", [None] * 4, eng, KEY)
    assert out["stored"] == 3 and out["rejected"] == [{"index": 1, "status": "rejected", "reasons": ["too_small"]}]
    rows = ctx.execute("SELECT * FROM biometric_templates").fetchall()
    assert len(rows) == 3 and all(len(r["nonce"]) == 12 and r["model_version"] == "fake-v1" for r in rows)
    assert all(unit(1, 0).tobytes() not in r["encrypted_embedding"] for r in rows)    # not plaintext
    meta = ctx.execute("SELECT metadata FROM audit_events WHERE action = 'enroll'").fetchone()[0]
    assert "templates=3" in meta                                                       # counts only, no vectors


def test_not_enough_usable_images_stores_nothing(ctx):
    grant(ctx, "s1")
    eng = FakeEngine([ok(unit(1, 0)), bad(), bad("blurry")])
    with pytest.raises(enroll.NotEnoughGoodImages) as e:
        enroll.enroll_student("s1", [None] * 3, eng, KEY)
    assert e.value.accepted == 1 and len(e.value.rejected) == 2
    assert ctx.execute("SELECT COUNT(*) FROM biometric_templates").fetchone()[0] == 0


def test_gallery_roundtrip_and_consent_withdrawal_removes_student(ctx):
    for sid in ("s1", "s2"):
        grant(ctx, sid)
    enroll.enroll_student("s1", [None] * 3, FakeEngine([ok(unit(1, 0))] * 3), KEY)
    enroll.enroll_student("s2", [None] * 3, FakeEngine([ok(unit(0, 1))] * 3), KEY)
    g = enroll.load_gallery(KEY, "fake-v1")
    assert set(g) == {"s1", "s2"} and g["s1"].shape == (3, 2)
    ctx.execute("INSERT INTO consents (student_id, consent_version, status, consented_at, withdrawn_at) "
                "VALUES ('s2', 'v1', 'withdrawn', '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')")
    ctx.commit()
    assert set(enroll.load_gallery(KEY, "fake-v1")) == {"s1"}


def test_gallery_ignores_disabled_templates_and_other_model_versions(ctx):
    grant(ctx, "s1")
    enroll.enroll_student("s1", [None] * 3, FakeEngine([ok(unit(1, 0))] * 3), KEY)
    ctx.execute("UPDATE biometric_templates SET disabled_at = '2026-12-06T00:00:00Z' WHERE id = 1")
    ctx.commit()
    assert enroll.load_gallery(KEY, "fake-v1")["s1"].shape[0] == 2
    assert enroll.load_gallery(KEY, "other-model") == {}


def test_gallery_with_wrong_key_fails_loudly(ctx):
    grant(ctx, "s1")
    enroll.enroll_student("s1", [None] * 3, FakeEngine([ok(unit(1, 0))] * 3), KEY)
    with pytest.raises(crypto.TemplateDecryptError):
        enroll.load_gallery(os.urandom(32), "fake-v1")


# ---------- real models (laptop only) ----------
@pytest.mark.skipif(not (MODELS / "face_detection_yunet_2023mar.onnx").is_file()
                    or not (MODELS / "face_recognition_sface_2021dec.onnx").is_file(), reason="ONNX models not present")
def test_real_engine_blank_image_has_no_face():
    eng = FaceEngine(MODELS / "face_detection_yunet_2023mar.onnx", MODELS / "face_recognition_sface_2021dec.onnx")
    res = eng.analyse(np.zeros((480, 640, 3), dtype=np.uint8))
    assert res.status == "no_face" and res.n_faces == 0 and eng.model_version.startswith("yunet-")
