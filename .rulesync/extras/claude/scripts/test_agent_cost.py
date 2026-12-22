"""Tests of the subagent cost measurement script (stdlib unittest: no pytest on the Mac)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agent_cost
from agent_cost import cost, measure, measure_cache, measure_jev, read_rate

DAY = "2026-10-15T10:00:00.000Z"


def line(msg_id: str, request: str, model: str = "claude-opus-5-5", output: int = 1000) -> str:
    return json.dumps({
        "timestamp": DAY, "requestId": request,
        "message": {"id": msg_id, "model": model, "usage": {"output_tokens": output}},
    })


class CostTest(unittest.TestCase):
    def test_opus_cost(self):
        self.assertAlmostEqual(cost("claude-opus-5-5", {"output_tokens": 1_000_000}), 20.0)

    def test_current_model_prices(self):
        for model, output, reading in (("claude-opus-5-6", 20.0, 0.20), ("claude-sonnet-5-6", 10.0, 0.10),
                                       ("claude-fable-5-2", 40.0, 0.20), ("claude-sonnet-5-5", 10.0, 0.10)):
            with self.subTest(model):
                self.assertAlmostEqual(cost(model, {"output_tokens": 1_000_000}), output)
                self.assertAlmostEqual(cost(model, {"cache_read_input_tokens": 1_000_000}), reading)

    def test_unknown_model_costs_nothing(self):
        self.assertEqual(cost("<synthetic>", {"output_tokens": 1_000_000}), 0.0)


class MeasureTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.project = self.root / "-project"
        self.project.mkdir()

    def test_deduplicates(self):
        (self.project / "a.jsonl").write_text(line("m1", "r1") + "\n")
        (self.project / "b.jsonl").write_text(line("m1", "r1") + "\n")
        cost_buckets = measure(self.root, "2026-10-15", "2026-10-16")
        self.assertAlmostEqual(sum(cost_buckets.values()), 0.02)

    def test_classifies_by_role(self):
        wf = self.project / "session" / "subagents" / "workflows" / "wf_x"
        wf.mkdir(parents=True)
        (wf / "agent-a.jsonl").write_text(line("m2", "r2") + "\n")
        (wf / "agent-a.meta.json").write_text(json.dumps(
            {"agentType": "workflow-subagent", "description": "verifier:correctness:0"}))
        cost_buckets = measure(self.root, "2026-10-15", "2026-10-16")
        self.assertIn("workflow:verifier / workflow-subagent", cost_buckets)

    def test_agent_alone_and_session(self):
        sub = self.project / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(line("m3", "r3") + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "general-purpose"}))
        (self.project / "session.jsonl").write_text(line("m4", "r4") + "\n")
        cost_buckets = measure(self.root, "2026-10-15", "2026-10-16")
        self.assertEqual(set(cost_buckets), {"agent:general-purpose", "main session"})

    def test_outside_period_is_ignored(self):
        (self.project / "a.jsonl").write_text(line("m5", "r5") + "\n")
        self.assertEqual(measure(self.root, "2026-10-16", "2026-10-17"), {})


def decision(crochet="router", choice="trivial", applique=True, ms=300, tokens=400, ts="2026-10-15T10:00:00Z"):
    return json.dumps({"ts": ts, "crochet": crochet, "choice": choice, "p": 0.9, "ms": ms,
                       "applique": applique, "tokens": tokens, "session": "s"})


class JevTest(unittest.TestCase):
    def setUp(self):
        self.ledger = Path(tempfile.mkdtemp()) / "decisions.jsonl"

    def write(self, *lines):
        self.ledger.write_text("\n".join(lines) + "\n")

    def test_decisions_by_hook_and_choice(self):
        self.write(decision(), decision(), decision(choice="skill test", applique=False),
                    decision("model", "search"))
        summary = measure_jev(self.ledger, "2026-10-15", "2026-10-16")
        self.assertEqual(summary["decisions"], 4)
        self.assertEqual(summary["hooks"]["router"]["total"], 3)
        self.assertEqual(summary["hooks"]["router"]["applied"], 2)
        self.assertEqual(summary["hooks"]["router"]["choice"], {"trivial": 2, "skill test": 1})

    def test_errors_median_latency_and_cost(self):
        error = json.dumps({"ts": "2026-10-15T10:00:00Z", "crochet": "loop", "choice": "error",
                             "error": "timeout", "ms": 1500, "applique": False, "tokens": 0, "session": "s"})
        self.write(decision(ms=100), decision(ms=300), decision(ms=900), error,
                    decision(tokens=1_000_000 - 1200))
        summary = measure_jev(self.ledger, "2026-10-15", "2026-10-16")
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["median_ms"], 300)
        self.assertAlmostEqual(summary["cost"], 0.042)

    def test_out_of_period_damaged_line_or_missing_ledger(self):
        self.write(decision(ts="2026-10-14T23:00:00Z"), "{not json", decision(ts="2026-10-16T00:00:00Z"))
        self.assertEqual(measure_jev(self.ledger, "2026-10-15", "2026-10-16")["decisions"], 0)
        self.assertEqual(measure_jev(self.ledger.with_name("nothing"), "2026-10-15", "2026-10-16")["decisions"], 0)

    def test_main_shows_section(self):
        self.write(decision(), decision("model", "search", applique=False))
        output = io.StringIO()
        with mock.patch.object(agent_cost, "LEDGER", self.ledger), \
                mock.patch.object(agent_cost, "ROOT", Path(tempfile.mkdtemp())), contextlib.redirect_stdout(output):
            agent_cost.main(["x", "2026-10-15", "2026-10-16"])
        text = output.getvalue()
        self.assertIn("Jev: 2 decisions", text)
        self.assertIn("router", text)
        self.assertIn("1 applied (100%)", text)  # router
        self.assertIn("0 applied (0%)", text)  # model

    def test_main_without_ledger_shows_no_section(self):
        output = io.StringIO()
        with mock.patch.object(agent_cost, "LEDGER", self.ledger.with_name("nothing")), \
                mock.patch.object(agent_cost, "ROOT", Path(tempfile.mkdtemp())), contextlib.redirect_stdout(output):
            agent_cost.main(["x", "2026-10-15", "2026-10-16"])
        self.assertNotIn("Jev", output.getvalue())


def cache_line(msg_id: str, entry: int, writing: int, reading: int, model: str = "claude-opus-5-5") -> str:
    usage = {"input_tokens": entry, "cache_creation_input_tokens": writing, "cache_read_input_tokens": reading}
    return json.dumps({"timestamp": DAY, "requestId": "r" + msg_id,
                       "message": {"id": msg_id, "model": model, "usage": usage}})


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.project = self.root / "-project"
        self.project.mkdir()

    def test_read_rate(self):
        self.assertAlmostEqual(read_rate({"entry": 100, "writing": 100, "reading": 800}), 0.8)
        self.assertEqual(read_rate({"entry": 0, "writing": 0, "reading": 0}), 0.0)

    def test_counters_per_bucket_and_cost_share_on_write(self):
        sub = self.project / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(cache_line("m1", 10, 1_000_000, 0) + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "agentkit:planner"}))
        (self.project / "session.jsonl").write_text(
            cache_line("m2", 0, 100, 900) + "\n" + cache_line("m3", 0, 0, 1000) + "\n")
        cache = measure_cache(self.root, "2026-10-15", "2026-10-16")
        self.assertEqual(cache["agent:agentkit:planner"]["writing"], 1_000_000)
        self.assertAlmostEqual(cache["agent:agentkit:planner"]["write_cost"], 5.0)
        self.assertEqual(cache["main session"]["reading"], 1900)
        self.assertAlmostEqual(read_rate(cache["main session"]), 0.95)

    def test_deduplicates_and_excludes_out_of_period(self):
        (self.project / "a.jsonl").write_text(cache_line("m1", 0, 10, 90) + "\n")
        (self.project / "b.jsonl").write_text(cache_line("m1", 0, 10, 90) + "\n")
        self.assertEqual(measure_cache(self.root, "2026-10-15", "2026-10-16")["main session"]["reading"], 90)
        self.assertEqual(measure_cache(self.root, "2026-10-16", "2026-10-17"), {})

    def test_main_shows_cache_from_worst_to_best(self):
        (self.project / "session.jsonl").write_text(cache_line("m1", 0, 1_000_000, 1_000_000) + "\n")
        sub = self.project / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(cache_line("m2", 0, 1_000_000, 0) + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "agentkit:planner"}))
        output = io.StringIO()
        with mock.patch.object(agent_cost, "LEDGER", self.root / "nothing"), \
                mock.patch.object(agent_cost, "ROOT", self.root), contextlib.redirect_stdout(output):
            agent_cost.main(["x", "2026-10-15", "2026-10-16"])
        text = output.getvalue()
        self.assertIn("Cache: read 33%", text)  # 1 M read out of 3 M
        lines = text.split("Cache: ")[1].splitlines()[1:]
        self.assertIn("write 100% of cost", lines[0])
        self.assertTrue(lines[0].endswith("agent:agentkit:planner") and lines[1].endswith("main session"))


if __name__ == "__main__":
    unittest.main()
