import json

from jev.transcript import last_message


def write(path, *entries):
    path.write_text("\n".join(json.dumps(e) for e in entries) + "\n")


def user(content, **extra):
    return {"type": "user", "message": {"role": "user", "content": content}, **extra}


def test_text_content(tmp_path):
    write(tmp_path / "t.jsonl", user("do this"))
    assert last_message(tmp_path / "t.jsonl") == "do this"


def test_text_blocks(tmp_path):
    write(tmp_path / "t.jsonl", user([{"type": "text", "text": "one"}, {"type": "text", "text": "two"}]))
    assert last_message(tmp_path / "t.jsonl") == "one\ntwo"


def test_last_message_wins_and_tool_results_are_ignored(tmp_path):
    write(tmp_path / "t.jsonl",
           user("first"), {"type": "assistant", "message": {"content": []}},
           user("second"),
           user([{"type": "tool_result", "tool_use_id": "x", "content": "output"}]))
    assert last_message(tmp_path / "t.jsonl") == "second"


def test_ignores_meta_and_subagents(tmp_path):
    write(tmp_path / "t.jsonl", user("real_dir"), user("meta", isMeta=True), user("lateral", isSidechain=True))
    assert last_message(tmp_path / "t.jsonl") == "real_dir"


def test_missing_or_messageless_file(tmp_path):
    assert last_message(tmp_path / "nothing.jsonl") == ""
    assert last_message(None) == ""
    write(tmp_path / "t.jsonl", {"type": "system"})
    assert last_message(tmp_path / "t.jsonl") == ""


def test_corrupted_line_ignored(tmp_path):
    (tmp_path / "t.jsonl").write_text(json.dumps(user("ok")) + "\n{not json\n")
    assert last_message(tmp_path / "t.jsonl") == "ok"


def test_only_reads_the_end_of_a_large_file(tmp_path):
    big = [user("at the very start")] + [{"type": "attachment", "x": "y" * 200}] * 200 + [user("recent")]
    write(tmp_path / "t.jsonl", *big)
    assert last_message(tmp_path / "t.jsonl", window=10_000) == "recent"
    write(tmp_path / "t.jsonl", *([user("at the very start")] + [{"type": "attachment", "x": "y" * 200}] * 200))
    assert last_message(tmp_path / "t.jsonl", window=10_000) == ""
