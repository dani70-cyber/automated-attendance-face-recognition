# 06 — Face Recognition and Liveness Design

## 1. Selected recognition approach

Use an embedding-based pipeline with pretrained OpenCV Zoo models as a candidate:
- YuNet: face detection.
- SFace: face embedding extraction.
- OpenCV: image processing and inference.
- NumPy: vector operations and evaluation.

The developer previously downloaded YuNet and SFace ONNX files. Reuse only after confirming the files exist and SHA-256 matches the official values recorded in the previous download script. Do not assume a filename or model file is valid solely because it exists.

## 2. Processing pipeline

```mermaid
flowchart TD
    A[Browser frame] --> B[Validate size/type]
    B --> C[YuNet face detection]
    C --> D{Face count?}
    D -->|0| E[No face: retry]
    D -->|1 or more| F[Per-face quality checks]
    F --> G[Align/crop face]
    G --> H[SFace embedding]
    H --> I[Compare with authorized enrolled gallery]
    I --> J{Threshold and ambiguity}
    J -->|Unknown| K[Reject / review]
    J -->|Uncertain| L[Manual review]
    J -->|Candidate| M[Liveness policy]
    M --> N{PAD result}
    N -->|Fail/uncertain| L
    N -->|Pass| O[Attendance policy]
    O --> P[Transactional duplicate check and insert]
```

Process each detected face independently. Do not silently ignore extra faces or assume one frame equals one student.

## 3. Enrollment

- Confirm active consent before capture.
- Capture multiple permitted images across reasonable pose/lighting variation.
- Reject blurry, too-small, occluded or badly aligned faces.
- Extract embeddings using the exact model version recorded in metadata.
- Aggregate multiple enrollment embeddings only after defining and testing a consistent strategy (e.g., normalized average or multiple templates).
- Encrypt template bytes before writing to SQLite.
- Record model/version and enrollment date.
- Do not retain raw images by default. If retained for the approved dataset, store separately under consent and retention rules.

## 4. Matching and open-set rejection

- Normalize vectors where appropriate.
- Use a documented similarity measure such as cosine similarity.
- Evaluate genuine and impostor score distributions.
- Select operating threshold on validation data; do not copy a tutorial default or the provisional `0.363` value from earlier code.
- Keep test data separate from threshold selection.
- Add an ambiguity margin or candidate-separation rule if validation supports it.
- Return `unknown` when no candidate crosses the calibrated threshold.
- Return `uncertain` when quality is low, candidates are too close or score lies in a configured review band.
- Never force a nearest identity.

A model score is not a probability unless it has been calibrated as one. Label it similarity, not confidence probability.

## 5. Multiple faces and group captures

For group photos, detect and evaluate each face separately. A single still group photo cannot prove active challenge-response liveness for every person. If the capture source is a still image, do not claim motion-based liveness.

The application may support:
- Individual check-in using a short bounded frame sequence for temporal PAD; and
- Group capture using only a separately evaluated passive PAD method, with uncertain cases sent to manual review.

If assignment constraints require a group workflow, document exactly how the two PAD strategies apply and their limitations. Do not mark all detected faces present merely because one frame contains them.

## 6. Liveness strategy A — single-frame texture/frequency

Candidate lightweight features:
- Local Binary Pattern (LBP) texture histogram.
- High-frequency / sharpness or spectral cues.
- Face-region texture statistics.

Evaluate print, phone screen and video replay samples separately. Texture methods are sensitive to camera, lighting, print quality, display pixel structure and compression. A high-quality replay may defeat simple texture cues.

Do not treat a heuristic threshold as a universal liveness detector. Calibrate and report per-attack performance.

## 7. Liveness strategy B — temporal/motion cues

Use a short sequence of frames from the live browser camera. Candidate cues:
- Face landmark movement across frames.
- Natural head pose change.
- Optical-flow or relative landmark displacement.
- Blink/motion cues only if reliably detectable under the capture setup.

A sequence of repeated frames or a replayed video may pass simplistic motion checks. Test replay attacks. If active randomized prompts are implemented (e.g., turn head left/right), define the prompt generation and response timing on the backend; a fixed prerecorded sequence is vulnerable to replay.

Do not claim that motion alone proves a live human.

## 8. Attendance decision policy

Automatic attendance requires all conditions:
1. Valid authenticated user and authorized session.
2. Session is open and eligible.
3. Face detection and quality checks pass.
4. Identity is known and not ambiguous.
5. Liveness policy passes for the capture mode.
6. No existing attendance row for the student/session.
7. Database transaction commits successfully.

Any unknown, uncertain, PAD failure, timeout, model error, consent withdrawal or database error means **no automatic attendance**.

## 9. Failure and privacy handling

- Bound image dimensions, upload bytes and frame count.
- Process in memory where possible.
- Delete temporary files in `finally` cleanup.
- Never include raw frames/embeddings in error messages or logs.
- Do not store a frame merely to support manual review; manual review can use a reason code and authorized recapture.
- Record model version and decision reason for reproducibility.

## 10. Model licensing and citation

Before submission, verify and record:
- Official model source URL.
- Exact model filename and SHA-256.
- Model license and attribution.
- OpenCV version.
- Model input preprocessing and output dimensions.
- Any additional dataset or model license.

Do not assume the code repository license automatically covers model weights or datasets.
