import json
import os
import stat

from jev import state

TWO_DAYS = 2 * 24 * 3600


def test_path_per_session_and_agent(tmp_path):
    assert state.path(tmp_path, "abc").name == "abc.json"
    assert state.path(tmp_path, "abc", "a1").name == "abc--a1.json"


def test_path_stays_inside_dir(tmp_path):
    assert state.path(tmp_path, "../../etc/passwd").parent == tmp_path


def test_reads_missing_or_damaged_file(tmp_path):
    empty = {"calls": 0, "replanned": False, "latest": []}
    assert state.read(tmp_path / "nothing.json") == empty
    (tmp_path / "damaged.json").write_text("{not json")
    assert state.read(tmp_path / "damaged.json") == empty
    (tmp_path / "task_list.json").write_text("[1]")
    assert state.read(tmp_path / "task_list.json") == empty


def test_written_with_600_then_read_back(tmp_path):
    path = state.path(tmp_path / "state", "s1")
    state.write(path, {"calls": 3, "replanned": True, "latest": []})
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert state.read(path)["calls"] == 3


def test_records_a_call_without_mutating_original():
    before = {"calls": 0, "replanned": False, "latest": []}
    after = state.record(before, "Bash", {"command": "ls /secret"}, {"stdout": "a\nb"})
    assert before["calls"] == 0 and before["latest"] == []
    assert after["calls"] == 1
    action = after["latest"][0]
    assert action["tool"] == "Bash" and action["result_size"] == len(json.dumps({"stdout": "a\nb"}, sort_keys=True))
    assert set(action) == {"tool", "args_fingerprint", "result_size", "result_fingerprint"}


def test_no_text_in_state():
    after = state.record({"calls": 0, "replanned": False, "latest": []},
                             "Bash", {"command": "cat password.txt"}, "very private content")
    raw = json.dumps(after)
    assert "password" not in raw and "private" not in raw


def test_keeps_the_last_four():
    e = {"calls": 0, "replanned": False, "latest": []}
    for i in range(6):
        e = state.record(e, "Read", {"n": i}, f"r{i}")
    assert e["calls"] == 6 and len(e["latest"]) == 4
    assert e["latest"][-1]["args_fingerprint"] == state.fingerprint({"n": 5})


def test_same_call_same_fingerprint():
    assert state.fingerprint({"a": 1, "b": 2}) == state.fingerprint({"b": 2, "a": 1})
    assert state.fingerprint("x") != state.fingerprint("y")


def test_reset_only_the_session(tmp_path):
    for name in ("s1.json", "s1--a1.json", "s10.json", "s2.json", "circuit_breaker"):
        (tmp_path / name).write_text("{}")
    state.reset(tmp_path, "s1")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["circuit_breaker", "s10.json", "s2.json"]


def test_cleans_old_files(tmp_path):
    old_file, fresh = tmp_path / "old_file.json", tmp_path / "fresh.json"
    old_file.write_text("{}"), fresh.write_text("{}")
    os.utime(old_file, (1000.0, 1000.0))
    os.utime(fresh, (1000.0 + TWO_DAYS, 1000.0 + TWO_DAYS))
    state.clean(tmp_path, now=1000.0 + TWO_DAYS + 60)
    assert [p.name for p in tmp_path.iterdir()] == ["fresh.json"]


def test_missing_dir_does_not_crash(tmp_path):
    state.reset(tmp_path / "nothing", "s1")
    state.clean(tmp_path / "nothing", now=1.0)
