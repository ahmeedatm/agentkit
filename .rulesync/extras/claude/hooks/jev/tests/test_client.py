import json
import stat
import time
import urllib.error

from fakes import Network as FakeNetwork
from jev.client import Jev

QUESTIONS = {"m": {"type": "choice", "instructions": "?", "criteria": {"a": "A", "b": "B"}},
             "n": {"type": "noul", "instructions": "?"}}
GOOD = {"model": "jev-1", "answers": {
    "m": {"type": "choice", "choice": "a", "confidence": 1.0, "probabilities": {"a": 0.9, "b": 0.1}},
    "n": {"type": "noul", "noul": 0.4}}, "usage": {"input_tokens": 388, "output_tokens": 52}}


def Network(body=GOOD, **kw):
    return FakeNetwork(body, **kw)


def jev(tmp_path, network, key="secret-key-123", clock=lambda: 1000.0):
    if key is not None:
        (tmp_path / "typesafe.key").write_text(key + "\n")
    return Jev(tmp_path / "typesafe.key", tmp_path / "state", open_url=network, clock=clock)


def test_valid_response(tmp_path):
    network = Network()
    result = jev(tmp_path, network).ask({"message": "hi"}, QUESTIONS)
    assert result.error is None
    assert result.responses["m"]["probabilities"]["a"] == 0.9
    assert result.tokens == 440
    assert result.ms >= 0


def test_request_is_sent(tmp_path):
    network = Network()
    jev(tmp_path, network).ask({"message": "hi"}, QUESTIONS)
    request, _ = network.requests[0]
    assert request.full_url == "https://api.typesafe.ai/v1/systemone"
    assert request.get_header("Authorization") == "Bearer secret-key-123"
    body = json.loads(request.data)
    assert body == {"model": "jev-latest", "state": {"message": "hi"}, "questions": QUESTIONS}


def test_missing_key_makes_no_call(tmp_path):
    network = Network()
    result = jev(tmp_path, network, key=None).ask({}, QUESTIONS)
    assert result.error == "missing_key" and result.responses is None
    assert network.requests == []


def test_http_error_opens_the_circuit_breaker(tmp_path):
    error = urllib.error.HTTPError("u", 500, "boom", {}, None)
    network = Network(error=error)
    client = jev(tmp_path, network)
    assert client.ask({}, QUESTIONS).error == "HTTPError"
    assert client.ask({}, QUESTIONS).error == "circuit_breaker"
    assert len(network.requests) == 1


def test_one_failure_pauses_briefly_and_repeated_ones_up_to_10_minutes(tmp_path):
    now = [1000.0]
    network = Network(error=OSError("network"))
    client = jev(tmp_path, network, clock=lambda: now[0])
    for pause in (15, 30, 60, 120, 240, 480, 600, 600):
        assert client.ask({}, QUESTIONS).error == "OSError"
        now[0] += pause - 1
        assert client.ask({}, QUESTIONS).error == "circuit_breaker"
        now[0] += 2
    assert len(network.requests) == 8


def test_a_success_resets_the_circuit_breaker(tmp_path):
    now = [1000.0]
    for network in (Network(error=OSError("x")), Network(error=OSError("x")), Network(body=GOOD)):
        jev(tmp_path, network, clock=lambda: now[0]).ask({}, QUESTIONS)
        now[0] += 100
    assert not (tmp_path / "state" / "circuit_breaker").exists()


def test_circuit_breaker_file_has_600_mode(tmp_path):
    jev(tmp_path, Network(error=OSError("x"))).ask({}, QUESTIONS)
    files = list((tmp_path / "state").iterdir())
    assert files and all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in files)


def test_invalid_json(tmp_path):
    result = jev(tmp_path, Network(body=b"<html>")).ask({}, QUESTIONS)
    assert result.error == "JSONDecodeError" and result.responses is None


def test_malformed_response(tmp_path):
    bad = {"answers": {"m": {"probabilities": {"a": 1.0}}}}  # question n is missing
    assert jev(tmp_path, Network(body=bad)).ask({}, QUESTIONS).error == "unreadable_response"


def test_non_numeric_noul_denied(tmp_path):
    bad = json.loads(json.dumps(GOOD))
    bad["answers"]["n"]["noul"] = "approved"
    assert jev(tmp_path, Network(body=bad)).ask({}, QUESTIONS).error == "unreadable_response"


def test_total_timeout_exceeded(tmp_path):
    start = time.monotonic()
    result = jev(tmp_path, Network(pause=1.0)).ask({}, QUESTIONS, timeout=0.05)
    assert result.error == "timeout"
    assert time.monotonic() - start < 0.5


def test_key_does_not_leak_into_result(tmp_path):
    result = jev(tmp_path, Network(error=OSError("secret-key-123"))).ask({}, QUESTIONS)
    assert "secret-key-123" not in repr(result)
