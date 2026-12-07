# ADR-004: Manifest vocabularies, consent references and optional `derived_from`

- Status: Accepted for the vocabularies and `consent_ref` rules (built, run on real rows); `derived_from` stays Proposed (checker support built, no edited copies exist)
- Date: 2026-12-03 (updated 2026-12-08 after the data-policy change, see ADR-005)

## Context

`docs/design/07` defines 12 manifest columns. The dataset is now the user's own photos (`P01`) plus public LFW images (ADR-005). Public web photos have no labels for lighting, pose or occlusion, and every row needs a recorded source. Some own photos may need local AI-assisted edits to widen the enrollment set; edited copies must never leak into validation or test.

## Decision

- **Optional column `derived_from`** (the `sample_id` of the source photo; empty for real captures). `scripts/dataset/manifest_check.py` enforces: the source exists; an edited copy shares participant and split with its source; edited copies are allowed only in `enroll`; edited copies are not counted in real-sample totals. Edits use local tools only.
- **Controlled vocabularies:** `split` = enroll/val/test; `lighting` = bright/normal/dim/unknown; `pose` = frontal/left/right/up/down/unknown; `occlusion` = none/glasses/mask/other/unknown. `unknown` is for public photos that carry no label; own photos should use real labels.
- **`consent_ref` kinds (replaces "any non-empty value"):** `SELF-Pxx` for the user's own images (must name the same `participant_id`) or `PUBLIC-<DATASET>` (for LFW: `PUBLIC-LFW`). Public rows must be `bona_fide`. One participant is either own or public, never both. The consent form is not used (ADR-005), so no `CF-` references and no consent tick-box.
- **Session separation:** a session cannot feed both enrollment and val/test. For public rows each web photo gets its own `session_id` (assumption: independent captures).
- **Reporting:** the checker prints own and public counts separately. For public rows it prints images per identity, not "test sessions", because one session per web photo would fake the 3+ sessions target. Targets are printed as targets, not results.

## Alternatives considered

- **No edited copies:** cleanest data, fewer enrollment variations; still possible, so `derived_from` is only used if really needed.
- **Separate manifest for public data:** easier to mix up; one manifest with a checked `consent_ref` kind is safer.
- **Free-text values:** easy to mistype and hard to count.
- **Names in the manifest or in paths:** rejected; public photos are copied to pseudonymous paths (`data/private/public_set/Pxx/`) and the name map stays in a local git-ignored file.

## Consequences

- Edited copies, if any, are reported as such and never inflate counts or results.
- If a vocabulary proves too narrow, the checker constants and this ADR change together.
- Own-photo rows must carry real lighting, pose and occlusion labels; the checker accepts `unknown` there too, so this is a manual discipline.

## Evidence/tests

- Synthetic data (sandbox): clean manifest passed; seven injected faults were all reported (bad hash, `SELF-` naming the wrong participant, public attack row, old `CF-` reference, session leakage, mixed own/public participant, bad lighting value); same seed gave an identical manifest.
- Laptop, real rows (7 Dec 2026, commit `c6da8fb`): 748 rows, all `PUBLIC-LFW` (60 identities: 40 known, 20 unknown); checker run twice, identical output, "no problems found". Own rows: 0.
- **Not tested:** real own-photo rows, real spoof rows, real `derived_from` rows.

## Follow-up

- Run the checker twice again once own photos and spoofs are added, and quote only its counts.
- Record `derived_from` as "not used" if no edited copies are made.