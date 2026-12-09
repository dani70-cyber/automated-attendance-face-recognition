"""Texture / frequency presentation-attack features (docs/design/06, section 6: PAD strategy A).

Pure functions: no models, no database, nothing stored. A face patch is cut from the frame, brought
to a fixed size, and three numbers are measured:
  sharpness  variance of the Laplacian (fine detail; blur from a screen or a print lowers it)
  hf_ratio   share of spectral energy at high spatial frequency
  peak       strongest isolated spectral peak (the pixel grid of a screen can cause moire peaks)

Nothing here decides anything. Thresholds come from data (scripts/eval/run_texture_eval.py) and are
NOT set in this file. These cues are weak on their own: a good replay can look natural
(doc 06, section 6), and the values depend on camera, light and compression.
"""
import cv2
import numpy as np

from .engine import resize_max

PATCH = 128
MARGIN = 0.15      # extra border around the detector box, as a fraction of the box size
MIN_BOX_PX = 24    # smaller boxes carry too little texture to measure
HF_START = 0.40    # radius where "high frequency" starts (0 = DC, 1 = Nyquist along an axis)
RING = (0.15, 0.90)  # radii searched for isolated peaks
AXIS_SKIP = 2      # ignore this many bins around both axes (window leakage)
RADIAL_BINS = 40
EPS = 1e-9

FEATURES = ("sharpness", "hf_ratio", "peak")

_yy, _xx = np.indices((PATCH, PATCH)) - PATCH // 2
_radius = np.hypot(_xx, _yy) / (PATCH / 2)
_window = np.outer(np.hanning(PATCH), np.hanning(PATCH)).astype(np.float32)
_ring = ((_radius >= RING[0]) & (_radius <= RING[1])
         & (np.abs(_xx) > AXIS_SKIP) & (np.abs(_yy) > AXIS_SKIP))
_bins = np.minimum((_radius * RADIAL_BINS).astype(int), RADIAL_BINS - 1)


def face_patch(img_bgr, box):
    """Grey PATCH x PATCH float32 crop. `box` is x, y, w, h in the resize_max(img) frame,
    which is the frame FaceEngine.analyse reports its boxes in."""
    img = resize_max(img_bgr)
    h, w = img.shape[:2]
    x, y, bw, bh = box
    if min(bw, bh) < MIN_BOX_PX:
        raise ValueError("face box too small for texture features")
    x0, y0 = max(0, int(round(x - bw * MARGIN))), max(0, int(round(y - bh * MARGIN)))
    x1, y1 = min(w, int(round(x + bw * (1 + MARGIN)))), min(h, int(round(y + bh * (1 + MARGIN))))
    if x1 - x0 < MIN_BOX_PX or y1 - y0 < MIN_BOX_PX:
        raise ValueError("face box outside the image")
    grey = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    return cv2.resize(grey, (PATCH, PATCH), interpolation=cv2.INTER_AREA).astype(np.float32)


def features(patch) -> dict:
    """The three numbers for one PATCH x PATCH grey patch. Always finite, also for a flat patch."""
    mag = np.abs(np.fft.fftshift(np.fft.fft2((patch - patch.mean()) * _window)))
    power = mag ** 2
    hf_ratio = power[_radius >= HF_START].sum() / (power[_radius > 0.02].sum() + EPS)

    # Peak: remove the usual fall-off of the spectrum (median per radius), keep the strongest outlier.
    log_mag = np.log(mag + EPS)
    resid = np.zeros_like(log_mag)
    for b in np.unique(_bins[_ring]):
        sel = _bins == b
        resid[sel] = log_mag[sel] - np.median(log_mag[sel])
    return {
        "sharpness": float(cv2.Laplacian(patch, cv2.CV_32F).var()),
        "hf_ratio": float(hf_ratio),
        "peak": float(resid[_ring].max()),
    }


def texture_features(img_bgr, box) -> dict:
    """Features of the face at `box` (see face_patch). Raises ValueError for an unusable box."""
    return features(face_patch(img_bgr, box))
