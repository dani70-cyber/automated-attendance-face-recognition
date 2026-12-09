import cv2
import numpy as np
import pytest

from app.vision.texture_pad import FEATURES, PATCH, face_patch, features, texture_features


def natural(seed=0, size=200):
    """Smooth, textured grey-ish image as a BGR frame (a stand-in for a face)."""
    rng = np.random.default_rng(seed)
    base = cv2.GaussianBlur(rng.normal(128, 60, (size, size)).astype(np.float32), (0, 0), 1.5)
    return cv2.cvtColor(np.clip(base, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def with_grating(img, period=6.0, amp=25):
    """Add a periodic pattern, like moire from a screen seen by a camera.
    Patterns finer than about 4 px are averaged away when the face is shrunk to the 128 px patch."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    wave = amp * np.sin(2 * np.pi * (xx + 0.6 * yy) / period)
    return np.clip(img.astype(np.float32) + wave[..., None], 0, 255).astype(np.uint8)


BOX = (20, 20, 160, 160)


def test_returns_all_features_finite():
    out = texture_features(natural(), BOX)
    assert set(out) == set(FEATURES)
    assert all(np.isfinite(v) for v in out.values())


def test_flat_image_is_finite_not_nan():
    out = texture_features(np.full((200, 200, 3), 90, np.uint8), BOX)
    assert all(np.isfinite(v) for v in out.values())
    assert out["sharpness"] == 0


def test_blur_lowers_sharpness_and_high_frequency():
    sharp = texture_features(natural(), BOX)
    soft = texture_features(cv2.GaussianBlur(natural(), (0, 0), 3), BOX)
    assert soft["sharpness"] < sharp["sharpness"] / 2
    assert soft["hf_ratio"] < sharp["hf_ratio"]


def test_fine_periodic_pattern_raises_peak_score():
    plain = texture_features(natural(), BOX)["peak"]
    screen = texture_features(with_grating(natural()), BOX)["peak"]
    assert screen > plain + 2.0


def test_same_input_same_output():
    img = natural(3)
    assert texture_features(img, BOX) == texture_features(img.copy(), BOX)


def test_patch_has_fixed_size_and_box_is_clamped_to_the_image():
    assert face_patch(natural(), BOX).shape == (PATCH, PATCH)
    assert face_patch(natural(), (150, 150, 100, 100)).shape == (PATCH, PATCH)   # runs past the edge


def test_unusable_boxes_raise():
    with pytest.raises(ValueError):
        face_patch(natural(), (20, 20, 10, 10))        # too small
    with pytest.raises(ValueError):
        face_patch(natural(), (400, 400, 60, 60))      # outside the image


def test_features_expects_patch_size():
    assert features(np.zeros((PATCH, PATCH), np.float32))["hf_ratio"] == 0
