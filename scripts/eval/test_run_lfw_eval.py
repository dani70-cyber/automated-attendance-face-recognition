import run_lfw_eval as ev


def test_frame_indices_are_even_and_bounded():
    assert ev.frame_indices(100, 10) == [5, 15, 25, 35, 45, 55, 65, 75, 85, 95]
    assert ev.frame_indices(4, 10) == [0, 1, 2, 3]
    assert ev.frame_indices(0, 10) == []


def test_vote_needs_strict_majority_of_usable_frames():
    assert ev.vote(["P01", "P01", None]) == "P01"
    assert ev.vote(["P01", None]) is None
    assert ev.vote([]) is None


def test_threshold_is_lowest_that_meets_far_cap():
    impostor = [(0.2, 1.0), (0.3, 1.0), (0.5, 1.0), (0.6, 1.0)]  # (score, weight)
    t = ev.pick_threshold(impostor, [0.55, 0.9], far_cap=0.25)
    assert 0.5 < t <= 0.55
    t0 = ev.pick_threshold(impostor, [0.55, 0.9], far_cap=0.0)
    assert 0.6 < t0 <= 0.9


def test_attack_detection_uses_either_column():
    base = {"session_id": "T1_bright", "attack_type": "unknown", "capture_type": "bona_fide"}
    assert ev.attack_of(base) is None
    assert ev.attack_of({**base, "attack_type": "phone_screen"}) == "phone_screen"
    assert ev.attack_of({**base, "capture_type": "video_replay"}) == "video_replay"
    assert ev.attack_of({**base, "session_id": "A2_dim"}) == "unlabelled_attack"