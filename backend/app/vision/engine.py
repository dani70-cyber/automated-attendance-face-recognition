"""Face detection, quality checks and embedding (docs/design/06, sections 2 and 3).
YuNet detects, SFace embeds. Quality limits are PROVISIONAL: they are not tuned on data yet.
Rule from ADR-005: when an image has several faces, the face nearest the image centre is used,
and the number of faces is reported, never hidden."""
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

MAX_SIDE = 640            # longest side is shrunk to this (never enlarged), same as the inference check
SCORE_TH = 0.9            # detector score threshold (same default as the inference check)


@dataclass(frozen=True)
class QualityConfig:
    min_face_px: int = 60          # face box width AND height in pixels, after the resize above
    min_blur: float | None = None  # variance of the Laplacian of the aligned face; None = not applied until measured
    require_inside: bool = True    # whole face box must lie inside the image


@dataclass
class FaceResult:
    box: tuple[float, float, float, float]    # x, y, w, h in the resized image
    score: float
    blur: float | None = None
    embedding: np.ndarray | None = None       # float32, length 128 for SFace, unit length
    reasons: list[str] = field(default_factory=list)   # quality failures, empty = acceptable


@dataclass
class ProcessResult:
    status: str                  # "no_face" | "ok" | "rejected"
    n_faces: int                 # faces at or above SCORE_TH
    central: FaceResult | None   # the chosen face (None for no_face)


def pick_central(boxes: list[tuple[float, float, float, float]], shape: tuple[int, int]) -> int:
    """Index of the box whose centre is nearest the image centre (ties: first)."""
    h, w = shape[:2]
    cx, cy = w / 2, h / 2
    d = [((x + bw / 2 - cx) ** 2 + (y + bh / 2 - cy) ** 2) for x, y, bw, bh in boxes]
    return int(np.argmin(d))


def quality_reasons(box, shape, blur, cfg: QualityConfig) -> list[str]:
    x, y, bw, bh = box
    h, w = shape[:2]
    out = []
    if min(bw, bh) < cfg.min_face_px:
        out.append("too_small")
    if cfg.require_inside and (x < 0 or y < 0 or x + bw > w or y + bh > h):
        out.append("cut_off")
    if cfg.min_blur is not None and blur is not None and blur < cfg.min_blur:
        out.append("blurry")
    return out


def resize_max(img: np.ndarray, max_side: int = MAX_SIDE) -> np.ndarray:
    h, w = img.shape[:2]
    scale = min(1.0, max_side / max(h, w))
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def read_image(path) -> np.ndarray:
    """imdecode copes with spaces and non-ASCII characters in Windows paths."""
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"cannot read image: {path}")
    return img


def _sha12(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


class FaceEngine:
    def __init__(self, yunet_path, sface_path, score_th: float = SCORE_TH, quality: QualityConfig | None = None):
        yunet_path, sface_path = Path(yunet_path), Path(sface_path)
        for p in (yunet_path, sface_path):
            if not p.is_file():
                raise FileNotFoundError(f"missing model: {p}")
        self.score_th = score_th
        self.quality = quality or QualityConfig()
        # stored with every template: a different model version means the template cannot be compared
        self.model_version = f"yunet-{_sha12(yunet_path)}+sface-{_sha12(sface_path)}"
        self._det = cv2.FaceDetectorYN.create(str(yunet_path), "", (320, 320), score_th, 0.3, 5000)
        self._rec = cv2.FaceRecognizerSF.create(str(sface_path), "")

    def analyse(self, img_bgr: np.ndarray) -> ProcessResult:
        """Detect faces, pick the central one, check quality, and embed it when acceptable."""
        img = resize_max(img_bgr)
        h, w = img.shape[:2]
        self._det.setInputSize((w, h))
        _, faces = self._det.detect(img)
        if faces is None or len(faces) == 0:
            return ProcessResult("no_face", 0, None)
        boxes = [tuple(float(v) for v in f[:4]) for f in faces]
        i = pick_central(boxes, img.shape)
        aligned = self._rec.alignCrop(img, faces[i])
        blur = float(cv2.Laplacian(cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        face = FaceResult(box=boxes[i], score=float(faces[i][-1]), blur=blur,
                          reasons=quality_reasons(boxes[i], img.shape, blur, self.quality))
        if face.reasons:
            return ProcessResult("rejected", len(faces), face)
        vec = self._rec.feature(aligned).flatten().astype(np.float32)
        face.embedding = vec / np.linalg.norm(vec)
        return ProcessResult("ok", len(faces), face)
