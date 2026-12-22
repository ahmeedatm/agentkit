import json
import stat

from jev import ledger


def lines(path):
    return [json.loads(l) for l in path.read_text().splitlines()]


def test_one_decision_one_line(tmp_path):
    path = tmp_path / "jev" / "decisions.jsonl"
    ledger.record(path, "router", "workflow investigate", 0.91234, 330, True, 440, "s1", clock=lambda: 0.0)
    assert lines(path) == [{"ts": "1970-01-01T00:00:00Z", "hook": "router", "choice": "workflow investigate",
                               "p": 0.912, "ms": 330, "applied": True, "tokens": 440, "session": "s1"}]


def test_file_is_mode_600_and_grows(tmp_path):
    path = tmp_path / "decisions.jsonl"
    ledger.record(path, "model", "search", 0.9, 10, True, 1, "s1")
    ledger.record(path, "model", "think", 0.7, 12, False, 1, "s1")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert [l["choice"] for l in lines(path)] == ["search", "think"]


def test_failure_records_choice_error_and_type(tmp_path):
    path = tmp_path / "decisions.jsonl"
    ledger.record_error(path, "loop", "timeout", 1500, "s2", clock=lambda: 0.0)
    line = lines(path)[0]
    assert line["choice"] == "error" and line["error"] == "timeout"
    assert line["applied"] is False and line["hook"] == "loop" and line["ms"] == 1500


def test_no_free_text_in_fields(tmp_path):
    path = tmp_path / "decisions.jsonl"
    ledger.record(path, "router", "trivial", 0.8, 1, True, 1, "s1")
    ledger.record_error(path, "router", "OSError", 1, "s1")
    fields = {k for l in lines(path) for k in l}
    assert fields <= {"ts", "hook", "choice", "p", "ms", "applied", "tokens", "session", "error"}


def test_inaccessible_disk_does_not_crash(tmp_path):
    (tmp_path / "block").write_text("I am a file")
    ledger.record(tmp_path / "block" / "decisions.jsonl", "router", "trivial", 0.8, 1, True, 1, "s1")
