"""Fake Jev network for tests: replaces urlopen, keeps the requests seen."""
import json
import time

USAGE = {"input_tokens": 388, "output_tokens": 52}


class Response:
    def __init__(self, body):
        self._body = body if isinstance(body, bytes) else json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self._body


class Network:
    def __init__(self, body=None, error=None, pause=0.0):
        self.body, self.error, self.pause, self.requests = body, error, pause, []

    def __call__(self, request, timeout=None):
        self.requests.append((request, timeout))
        time.sleep(self.pause)
        if self.error:
            raise self.error
        return Response(self.body)

    def states(self):
        return [json.loads(r.data)["state"] for r, _ in self.requests]


def choice(name, option, p, others=()):
    """Jev answer to a `choice` question: `option` wins with probability p."""
    probs = {option: p, **{a: (1 - p) / max(len(others), 1) for a in others}}
    return {name: {"type": "choice", "choice": option, "confidence": p, "probabilities": probs}}


def noul(**values):
    return {n: {"type": "noul", "noul": v} for n, v in values.items()}


def payload(*responses):
    return {"model": "jev-1", "answers": {k: v for r in responses for k, v in r.items()}, "usage": USAGE}
