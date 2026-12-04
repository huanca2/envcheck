from envcheck import compare


def test_matching_envs_are_ok():
    report = compare({"A": "1", "B": "2"}, {"A": "", "B": ""})
    assert report.ok
    assert report.missing == report.extra == []


def test_missing_keys_keep_template_order():
    report = compare({"B": "1"}, {"C": "", "A": "", "B": ""})
    assert report.missing == ["C", "A"]
    assert not report.ok


def test_extra_keys_fail_unless_allowed():
    assert compare({"A": "1", "X": "1"}, {"A": ""}).extra == ["X"]
    assert not compare({"A": "1", "X": "1"}, {"A": ""}).ok
    assert compare({"A": "1", "X": "1"}, {"A": ""}, allow_extra=True).ok


def test_empty_values_only_fail_with_check_empty():
    report = compare({"A": "  "}, {"A": "default"})
    assert report.empty == ["A"]
    assert report.ok
    assert not compare({"A": ""}, {"A": ""}, check_empty=True).ok


def test_ignored_keys_are_skipped_everywhere():
    report = compare(
        {"X": "", "E": ""}, {"M": "", "E": ""}, ignore=["M", "X", "E"], check_empty=True
    )
    assert report.ok
    assert report.missing == report.extra == report.empty == []


def test_report_never_contains_values():
    report = compare({"SECRET": "hunter2", "EXTRA": "s3cr3t"}, {"SECRET": "", "MISSING": "x"})
    assert "hunter2" not in repr(report.to_dict())
    assert "s3cr3t" not in repr(report.to_dict())
