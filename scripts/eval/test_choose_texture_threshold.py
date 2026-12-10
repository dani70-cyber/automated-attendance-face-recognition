import pytest

import choose_texture_threshold as ct


def row(group, value, split=""):
    return {"group": group, "split": split, ct.FEATURE: value}


def test_threshold_is_lowest_val_value_when_few_samples():
    assert ct.pick_threshold([0.03, 0.01, 0.02]) == 0.01


def test_threshold_skips_the_bottom_tail_when_many_samples():
    values = [i / 100 for i in range(1, 41)]        # 40 values; 5% cap rejects the lowest 2
    assert ct.pick_threshold(values) == 0.03


def test_no_bona_fide_val_is_an_error():
    with pytest.raises(ValueError):
        ct.pick_threshold([])


def test_accept_means_greater_or_equal():
    rows = [row("bona_fide", 0.01), row("bona_fide", 0.005)]
    assert ct.accepted(rows, 0.01) == 1


def test_report_counts_bpcer_and_apcer():
    rows = [row("bona_fide", 0.02, "test"), row("bona_fide", 0.004, "test"),
            row("phone_screen", 0.001, "test"), row("phone_screen", 0.02, "test"),
            row("photo_clip", 0.002)]
    text = "\n".join(ct.report(rows, 0.01))
    assert "BPCER test" in text and "rejected 1/2" in text
    assert "phone_screen" in text and "accepted 1/2" in text
    assert "photo_clip" in text and "accepted 0/1" in text
    assert "an attack reaches the threshold" in text
