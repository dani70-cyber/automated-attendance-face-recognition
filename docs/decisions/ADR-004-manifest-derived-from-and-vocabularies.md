# ADR-004: Optional `derived_from` manifest column and controlled vocabularies

- Status: Proposed (checker built and tested on synthetic data only; no real rows yet)
- Date: 2026-12-03

## Context

`docs/design/07` defines 12 manifest columns. The dataset is small (3 to 5 people), and some photos may need local AI-assisted edits (for example lighting changes) to widen the enrollment set. Edited copies must be tracked so they never leak into validation or test results.

## Decision

- Add an **optional column `derived_from`** (the `sample_id` of the source photo) to the manifest; it is empty for real captures. `scripts/dataset/manifest_check.py` enforces:
  - the source must exist in the manifest;
  - an edited copy shares participant and split with its source;
  - edited copies are allowed only in `enroll`, never in `val` or `test`;
  - edited copies are not counted in the real-sample totals.
- **Controlled vocabularies:** `split` = enroll/val/test; `lighting` = bright/normal/dim; `pose` = frontal/left/right/up/down; `occlusion` = none/glasses/mask/other.
- **Session separation:** a session cannot feed both enrollment and val/test.
- Editing uses local tools only (the consent promise says photos never leave the laptop). It needs a tick-box in the consent form and is logged as a deviation from the pack.

## Alternatives considered

- **No edited copies:** the cleanest data, but fewer enrollment variations.
- **Separate manifest for edited files:** easier to forget; one manifest with a checked column is safer.
- **Free-text values:** easy to mistype and hard to count.

## Consequences

- Edited copies must be reported as such and never inflate dataset counts or evaluation results.
- The consent form needs wording for edited copies (Section 11, Step 2 gaps).
- If the vocabularies prove too narrow, the checker constants must change together with this ADR.

## Evidence/tests

- Synthetic 75-row manifest: the clean one passed; one with 4 injected faults (bad hash, session leakage, bad lighting value, edited copy in test) reported all 4.
- Laptop: ran on the empty header-only manifest, 0 rows, "no problems found".
- **Not tested:** real rows and real hashes. All dataset counts are zero.

## Follow-up

- Run the checker twice on the real manifest once photos exist, and quote only its counts.
- Change status to Accepted only if edited copies are actually used; otherwise record "not used".
