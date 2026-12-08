"""Enrollment and gallery loading (docs/design/06, section 3).
Consent is checked first. Only encrypted embeddings are stored; the images are not kept."""
from .. import audit
from ..db import get_db
from ..students.consent import has_valid_consent
from . import crypto

ALGORITHM = "sface"
MIN_TEMPLATES = 3          # PROVISIONAL: minimum accepted images per student


class ConsentRequired(Exception):
    pass


class NotEnoughGoodImages(Exception):
    def __init__(self, accepted, rejected):
        super().__init__(f"{accepted} usable image(s), need more")
        self.accepted, self.rejected = accepted, rejected


def enroll_student(student_id, images, engine, key: bytes, actor_user_id=None, min_templates: int = MIN_TEMPLATES) -> dict:
    """All or nothing: either every accepted embedding is stored, or none."""
    if not has_valid_consent(student_id):
        audit.record("enroll", "denied", actor_user_id, "student", student_id, "no_valid_consent")
        raise ConsentRequired(student_id)
    vectors, rejected = [], []
    for n, img in enumerate(images):
        res = engine.analyse(img)
        if res.status == "ok":
            vectors.append(res.central.embedding)
        else:
            rejected.append({"index": n, "status": res.status, "reasons": res.central.reasons if res.central else []})
    if len(vectors) < min_templates:
        audit.record("enroll", "failure", actor_user_id, "student", student_id,
                     f"usable={len(vectors)} rejected={len(rejected)}")
        raise NotEnoughGoodImages(len(vectors), rejected)
    db = get_db()
    version = crypto.key_version()
    with db:    # one transaction
        for vec in vectors:
            ct, nonce = crypto.encrypt_embedding(key, vec, student_id, engine.model_version)
            db.execute("INSERT INTO biometric_templates (student_id, algorithm, model_version, encrypted_embedding, "
                       "nonce, key_version) VALUES (?, ?, ?, ?, ?, ?)",
                       (student_id, ALGORITHM, engine.model_version, ct, nonce, version))
    audit.record("enroll", "success", actor_user_id, "student", student_id,
                 f"templates={len(vectors)} rejected={len(rejected)}")
    return {"stored": len(vectors), "rejected": rejected}


def load_gallery(key: bytes, model_version: str) -> dict:
    """student_id -> matrix of unit vectors, for templates of this model version that are not disabled
    and whose student still has valid consent and is active."""
    import numpy as np
    rows = get_db().execute("SELECT student_id, model_version, encrypted_embedding, nonce FROM biometric_templates "
                            "WHERE disabled_at IS NULL AND model_version = ? ORDER BY id", (model_version,)).fetchall()
    allowed, gallery = {}, {}
    for r in rows:
        sid = r["student_id"]
        if sid not in allowed:
            allowed[sid] = has_valid_consent(sid)
        if allowed[sid]:
            gallery.setdefault(sid, []).append(
                crypto.decrypt_embedding(key, r["encrypted_embedding"], r["nonce"], sid, r["model_version"]))
    return {sid: np.vstack(vs) for sid, vs in gallery.items()}
