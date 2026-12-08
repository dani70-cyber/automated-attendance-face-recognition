"""Template encryption (docs/design/05): AES-256-GCM, key from the environment, never in the DB or git.
The ciphertext is bound to the student and model version through associated data, so a row copied
to another student or model version fails to decrypt."""
import base64
import os

import numpy as np
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

KEY_ENV = "TEMPLATE_KEY"                  # base64 of 32 random bytes
KEY_VERSION_ENV = "TEMPLATE_KEY_VERSION"  # label stored with each template, so keys can be rotated later


class TemplateKeyError(RuntimeError):
    pass


class TemplateDecryptError(RuntimeError):
    pass


def load_key(value: str | None = None) -> bytes:
    raw = value if value is not None else os.environ.get(KEY_ENV, "")
    if not raw:
        raise TemplateKeyError(f"{KEY_ENV} is not set (see .env.example)")
    try:
        key = base64.b64decode(raw, validate=True)
    except ValueError as exc:
        raise TemplateKeyError(f"{KEY_ENV} is not valid base64") from exc
    if len(key) != 32:
        raise TemplateKeyError(f"{KEY_ENV} must decode to exactly 32 bytes (AES-256)")
    return key


def key_version() -> str:
    return os.environ.get(KEY_VERSION_ENV, "k1")


def _aad(student_id: str, model_version: str) -> bytes:
    return f"{student_id}|{model_version}".encode("utf-8")


def encrypt_embedding(key: bytes, vec: np.ndarray, student_id: str, model_version: str) -> tuple[bytes, bytes]:
    """Return (ciphertext including the GCM tag, 12-byte random nonce)."""
    nonce = os.urandom(12)
    plain = np.asarray(vec, dtype=np.float32).tobytes()
    return AESGCM(key).encrypt(nonce, plain, _aad(student_id, model_version)), nonce


def decrypt_embedding(key: bytes, ciphertext: bytes, nonce: bytes, student_id: str, model_version: str) -> np.ndarray:
    try:
        plain = AESGCM(key).decrypt(nonce, ciphertext, _aad(student_id, model_version))
    except InvalidTag as exc:
        raise TemplateDecryptError("template failed authentication (wrong key, student or model version, or tampered)") from exc
    return np.frombuffer(plain, dtype=np.float32).copy()
