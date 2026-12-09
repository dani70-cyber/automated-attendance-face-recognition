"""Head-turn challenge using YuNet landmarks.

Directions are the person's own left/right in an UNMIRRORED camera frame.
Thresholds are provisional until measured. This is a basic check: a replayed
video that happens to turn the requested way can pass it.
"""
import secrets

import cv2
import numpy as np

DIRECTIONS = ("left", "right")
FRONTAL = 0.12   # |offset| at or below this counts as facing the camera
TURNED = 0.35    # |offset| at or above this counts as a turn
MAX_GAP = 2      # consecutive sampled frames without a face allowed mid-challenge


def new_challenge() -> str:
    return secrets.choice(DIRECTIONS)


def head_offset(right_eye, left_eye, nose) -> float:
    """Nose position along the eye line, relative to the eye distance."""
    right_eye, left_eye, nose = (np.asarray(p, float) for p in (right_eye, left_eye, nose))
    axis = left_eye - right_eye
    return float((nose - (right_eye + left_eye) / 2) @ axis / (axis @ axis))


def judge(offsets, direction):
    """offsets: one value per sampled frame, None if no face. Returns (passed, reason)."""
    if direction not in DIRECTIONS:
        raise ValueError(f"unknown direction: {direction}")
    sign = 1 if direction == "left" else -1
    started, gap = False, 0
    for value in offsets:
        if value is None:
            gap += 1
            if started and gap > MAX_GAP:
                return False, "face_lost"
            continue
        gap = 0
        if not started:
            started = abs(value) <= FRONTAL
        elif value * sign >= TURNED:
            return True, "turned"
        elif value * sign <= -TURNED:
            return False, "wrong_direction"
    return False, "no_turn" if started else "no_frontal_start"


class LandmarkDetector:
    def __init__(self, yunet_path, score_th=0.8, max_side=640):
        self.max_side = max_side
        self.net = cv2.FaceDetectorYN.create(str(yunet_path), "", (320, 320), score_th)

    def offset(self, img_bgr):
        """Head offset of the largest face, or None if no face is found."""
        scale = min(1.0, self.max_side / max(img_bgr.shape[:2]))
        if scale < 1:
            img_bgr = cv2.resize(img_bgr, None, fx=scale, fy=scale)
        self.net.setInputSize((img_bgr.shape[1], img_bgr.shape[0]))
        _, faces = self.net.detect(img_bgr)
        if faces is None:
            return None
        face = max(faces, key=lambda f: f[2] * f[3])
        return head_offset(face[4:6], face[6:8], face[8:10])
