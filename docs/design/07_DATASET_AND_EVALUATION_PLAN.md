# 07 — Dataset and Evaluation Plan

## 1. Dataset components

Maintain three clearly separated data sources:

1. **Public benchmark:** a clean, appropriately licensed face/PAD benchmark selected for a defined evaluation protocol.
2. **Consented class dataset:** collected locally under written consent for enrollment and realistic class testing.
3. **Unknown/attack set:** consenting unknown identities and presentation-attack samples (print, phone screen, video replay).

Never mix test identities/images into enrollment or threshold tuning. Keep identity-level separation where the protocol requires it.

## 2. Assignment minimum targets

| Data component | Target from brief | Actual count |
|---|---:|---:|
| Consenting identities | 30–50 | Record actual |
| Enrollment images per identity | 10+ | Record actual |
| Realistic test sessions | 3+ | Record actual |
| Unknown identities | 10+ | Record actual |
| Spoof samples | 100+ total | Record per attack type |
| Public benchmark | At least one clean benchmark | Record source/license/protocol |

Targets are not results. Do not fabricate counts or label partial data as complete.

## 3. Collection protocol

For each consenting participant:
- Assign a pseudonymous participant ID.
- Store consent version/status and date separately from image filenames.
- Capture enrollment images with varied but realistic pose, distance and lighting.
- Capture test sessions at different times/conditions.
- Record camera, resolution, approximate lighting condition, pose/occlusion labels and session ID.
- Avoid unnecessary demographic data. If subgroup analysis is required, collect only ethically approved, voluntarily provided categories and explain sample-size limitations.
- Keep raw faces local and access-restricted.
- Record withdrawal and deletion requests.

## 4. Manifest format

Use CSV/JSON manifest metadata, not personal names:

```text
sample_id,participant_id,split,session_id,capture_type,attack_type,lighting,pose,occlusion,consent_ref,relative_path,sha256
```

Do not place raw images, student names, student numbers or consent forms in the public repository. A sanitized manifest with pseudonymous IDs may be committed if safe.

Generate SHA-256 for each local dataset file. Verify manifest hashes before experiments. Because the laptop has shown intermittent decompression/read anomalies, verify key inputs and rerun important experiments.

## 5. Split policy

- Enrollment/gallery split: only permitted enrollment captures.
- Validation split: threshold and policy tuning.
- Test split: held-out identities/sessions as appropriate; do not tune against it.
- Public benchmark: preserve official protocol and report any deviation.
- Do not randomly split near-duplicate frames from the same short video across train and test; this leaks capture conditions.

## 6. Recognition metrics

Report:
- FAR: impostor attempts incorrectly accepted.
- FRR: genuine attempts incorrectly rejected.
- EER: operating point where FAR and FRR are equal under the stated protocol.
- ROC or DET curve.
- Precision, recall and F1 for identity/attendance decisions.
- Open-set unknown rejection performance, including unknown false accepts.
- Confusion matrix and error examples.

Define denominators and protocol explicitly. Report counts alongside percentages, especially for small datasets.

## 7. Liveness metrics

Report per attack type:
- APCER: attack presentations incorrectly classified as bona fide.
- BPCER: bona fide presentations incorrectly classified as attacks.
- Total sample counts and confidence limitations.

Separate print, phone-screen and video-replay results. Do not hide a weak attack category in one aggregate score.

## 8. Robustness and fairness

Evaluate where data permits:
- Low/bright lighting.
- Frontal and angled faces.
- Near/far distance.
- Glasses, masks or partial occlusion.
- Crowded/multiple-face scenes.
- Different camera sessions.

For subgroup analysis, only use ethically collected and sufficiently sized groups. State small-sample limitations; do not infer broad demographic fairness from a tiny class sample.

## 9. Latency and resource measurement

Record:
- CPU model, RAM, OS, Python and OpenCV versions.
- Image resolution and number of faces.
- Detection time, embedding time, matching time and total request time.
- Median, 90th percentile and maximum across repeated runs.
- Peak memory where practical.
- Cold-start vs warm inference.

The 1–2 second/person target is a target, not a guarantee. Report actual results on the stated laptop.

## 10. Ablation and error analysis

At least one ablation, for example:
- Recognition with and without alignment/quality filtering; or
- Texture-only PAD vs temporal-only PAD vs combined policy.

Choose the ablation before viewing final test results. Document false accepts, false rejects, unknown errors, PAD failures and manual-review cases with privacy-safe examples.

## 11. Reproducibility

Each experiment should record:
- Script and Git commit.
- Model filename/hash/version.
- Dataset manifest hash.
- Config and threshold.
- Random seed where relevant.
- Hardware/software versions.
- Start/end time.
- Raw metric counts and summary.

Run critical embedding/evaluation checks twice and compare. If results differ unexpectedly, investigate before reporting.
