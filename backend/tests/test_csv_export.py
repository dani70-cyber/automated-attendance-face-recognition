from app.attendance.routes import csv_safe


def test_csv_safe_prefixes_formula_cells():
    for evil in ("=1+1", "+cmd", "-2", "@SUM(A1)", "\tx"):
        assert csv_safe(evil).startswith("'")


def test_csv_safe_leaves_normal_text_alone():
    assert csv_safe("Daniyal") == "Daniyal"
    assert csv_safe("S002") == "S002"
    assert csv_safe(None) == ""
