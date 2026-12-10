from pathlib import Path

from ..vision.engine import FaceEngine
from ..vision.liveness import LandmarkDetector
from ..vision.texture_pad import texture_features
from .policy import Observation

SCORE_TH = 0.8   # same as the liveness detector, so turned faces are not dropped by one and kept by the other


class Recognizer:
    def __init__(self, models_dir):
        yunet = Path(models_dir) / "face_detection_yunet_2023mar.onnx"
        self.engine = FaceEngine(yunet, Path(models_dir) / "face_recognition_sface_2021dec.onnx", score_th=SCORE_TH)
        self.landmarks = LandmarkDetector(yunet, score_th=SCORE_TH)

    def observe(self, img) -> Observation:
        res = self.engine.analyse(img)
        offset = self.landmarks.offset(img) if res.n_faces == 1 else None
        texture = None
        if res.n_faces == 1 and res.central is not None:
            try:
                texture = texture_features(img, res.central.box)["hf_ratio"]
            except ValueError:      # box too small or outside the image: no texture value
                pass
        return Observation(res.n_faces, offset, res.central.embedding if res.central else None, texture)
