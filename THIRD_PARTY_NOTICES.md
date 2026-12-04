# Third-party notices

Items are ticked only where the source was actually checked (models 1 Dec 2026; LFW dataset 5 Dec 2026). Unticked items are still open.

## Models (OpenCV Zoo, https://github.com/opencv/opencv_zoo)

### YuNet (face detection)
- [x] Source: `models/face_detection_yunet/` in OpenCV Zoo (main branch, commit not pinned)
- [x] File: `face_detection_yunet_2023mar.onnx`, 232589 bytes
- [x] SHA-256: `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` (local file matches the official LFS pointer)
- [x] License: MIT, per the LICENSE file in the zoo folder
- [x] Copyright line in that LICENSE: Copyright (c) 2020 Shiqi Yu
- [ ] Training data license: not checked

### SFace (face embedding)
- [x] Source: `models/face_recognition_sface/` in OpenCV Zoo (main branch, commit not pinned)
- [x] File: `face_recognition_sface_2021dec.onnx`, 38696353 bytes
- [x] SHA-256: `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` (local file matches the official LFS pointer)
- [x] License: Apache License 2.0, per the zoo folder README and LICENSE
- [ ] Original authors or paper attribution: not checked
- [ ] Training data license: not checked

## Public dataset (other identities and unknown people)

### LFW (Labeled Faces in the Wild)
- [x] Source used: figshare mirror `https://ndownloader.figshare.com/files/5976018` (the file scikit-learn's loader uses). Official site `http://vis-www.cs.umass.edu/lfw/` was unreachable on 5 Dec 2026 (DNS error on the laptop)
- [x] File: `lfw.tgz`, 180566744 bytes, downloaded 5 Dec 2026 to `data/private/lfw/`
- [x] SHA-256: `055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0` (computed on the laptop with `Get-FileHash`; matches the checksum in scikit-learn's source)
- [x] Citation: G. B. Huang, M. Ramesh, T. Berg, E. Learned-Miller, Labeled Faces in the Wild: A Database for Studying Face Recognition in Unconstrained Environments, University of Massachusetts, Amherst, Technical Report 07-49, October 2007
- [x] Content: web-collected photos of public figures; the people pictured did not consent to this use
- [x] Use: coursework evaluation only; images stay in git-ignored `data/private/`, never committed or redistributed
- [ ] License or terms: not found (official site unreachable; no terms text on the mirror pages checked). No license is claimed
- [ ] Instructor approval to use LFW and to count its identities: pending
- [ ] Protocol and identity selection: not chosen

## Other
- [ ] OpenCV (opencv-python-headless 5.1.0.95): license not checked
- [ ] Python and npm dependencies: license review