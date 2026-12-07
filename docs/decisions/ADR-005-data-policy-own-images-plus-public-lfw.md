# ADR-005: Data policy change: own images plus public LFW, no classmate images

- Status: Accepted (user decision 2026-12-05; manifest built 2026-12-07). Open: the official LFW terms were not confirmed.
- Date: 2026-12-08 (decision date 2026-12-05)
- Relates to: pack files `05`, `07`, `10` (section 6 change control); ADR-004; open items O-06, O-07, O-08

## Context

The pack planned a consented class dataset (30 to 50 identities, 10 or more enrollment images each, 3 or more test sessions, 10 or more unknown people) collected under written consent. On 5 Dec 2026 the user decided that images of classmates and friends cannot be used. Collecting that many consenting people was already not realistic: none had sent data, and only 2 to 4 friends had been asked. The current design (local Flask, SQLite, own consent gate for the app's students) cannot produce a class dataset without other people's faces.

## Decision

1. **No images of classmates or friends** in the dataset. Own images (`P01`) are used for enrollment, validation and test, and for all spoof attempts (print, phone screen, video replay). A consent form is not required for own images; the manifest uses `consent_ref = SELF-P01`.
2. **Public dataset: LFW (Labeled Faces in the Wild)**, used for coursework evaluation only, kept local and git-ignored, never redistributed and never loaded into the app database. Source: figshare mirror (official site unreachable), hash verified. Terms **not confirmed** (official site unreachable). The user decided on 2026-12-08 that no instructor approval is needed for this coursework use; the report states the use and the unconfirmed terms.
3. **Categories:** known = LFW identities with many photos (the pretend roster) plus `P01`; unknown = LFW identities never enrolled; spoof = the user's own presentation attacks.
4. **Selection** by `scripts/dataset/add_lfw.py` with fixed seed 2026: 40 known identities (10 enroll, 4 val, 4 test images each, from the 74 LFW identities with 18 or more images) and 20 unknown identities (from the 5438 with 1 to 5 images; half in val, half in test). IDs `P02` to `P61`; names only in the local file `data/private/lfw_id_map.csv`; manifest `consent_ref = PUBLIC-LFW`.
5. **Background rule (applies in M4, not yet built):** detect with YuNet, take the face nearest the image centre, align and crop before the embedding; same steps for own photos. Images with no face or several faces are counted and reported, not dropped silently.
6. `P01` is also enrolled, so that spoofs of `P01` can test the liveness methods (Claude's proposal, user has not objected).
7. **Edited copies** (AI-changed poses or backgrounds) are only for own photos, in `enroll` only, local tools only, and only if really needed (ADR-004).
8. **No friend or classmate photo is used anywhere**, including the early inference check (decided 2026-12-08). Any such photo left in `data/private/` is outside the manifest and outside every evaluation; the 4.2 numbers that depended on it are not quoted.

## Alternatives considered

- **Consented class data:** the pack's original plan; rejected by the user's decision and by time (7 days left on 5 Dec).
- **Own photos only:** too few identities for open-set rejection and FAR/FRR figures.
- **Another public benchmark with written terms:** none chosen in the time available.
- **Scraped web photos:** rejected; identities unverifiable and licenses unknown.

## Consequences (state these in the report)

- The "known roster" is public figures from news photos, not a real class; the identity count (60 public) is not a consented class dataset and is reported separately from own data.
- LFW photos were collected from the web without consent from the people shown, and the images skew white, male and older.
- LFW images are already centred face crops, so detection and recognition on them are easier than on webcam frames.
- Own data covers one person: identity results from own photos, real test sessions and all spoof and liveness results show one face only.
- Public rows count one "session" per photo, so they cannot support claims about multiple capture sessions.
- Pack deviations to log: `07` section 1 item 2 (consented class dataset) replaced; `05` consent form unused for dataset collection; `07` targets reported as targets with actual counts beside them. The app's own consent gate for enrolled students (ADR-003) is unchanged.

## Evidence/tests

- LFW scan (laptop dry run, 7 Dec): 5749 identities, 13233 images; 74 with 18 or more images, 5438 with 1 to 5.
- `add_lfw.py` on the laptop: 748 rows written (enroll 400, val 178, test 170; 60 identities, 40 known and 20 unknown).
- `manifest_check.py` run twice on the real manifest: identical output, "no problems found", 0 own rows. Committed as `c6da8fb` (local at the time of writing).
- **Not done:** LFW terms check, own photos, background rule implementation.

## Follow-up

- If the LFW terms are found to forbid this use, replace the public source and rerun the selection script with the same checks.
- Add own photos and spoofs, then rerun the checker.
