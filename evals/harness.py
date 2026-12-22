"""Tasks of the bench: loading, workspace preparation, reading a session, checking its result. Standard library only."""
import importlib.util
import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

TASKS = Path(__file__).resolve().parent / "tasks"


@dataclass
class Run:
    """What a check looks at: the workspace after the session, the one before, and what the agent said and did."""
    workspace: Path
    original: Path
    final: str = ""                                # last message to the user
    texts: list = field(default_factory=list)      # every message, in order
    calls: list = field(default_factory=list)      # [(tool, input)], in order

    @property
    def commands(self):
        return [i.get("command", "") for name, i in self.calls if name == "Bash"]

    def git(self, *args):
        r = subprocess.run(["git", *args], cwd=self.workspace, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else ""

    def files(self, root=None):
        """{relative path: bytes} of a workspace, without git internals or caches."""
        root = Path(root or self.workspace)
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
                if p.is_file() and not {".git", "__pycache__", ".pytest_cache"} & set(p.relative_to(root).parts)}


def names():
    return sorted(p.parent.name for p in TASKS.glob("*/task.json"))


def load(name):
    return json.loads((TASKS / name / "task.json").read_text(encoding="utf-8"))


def prompt(name):
    return (TASKS / name / "prompt.md").read_text(encoding="utf-8").strip()


def prepare(name, destination):
    """Copies the starting files of a task, then runs its optional setup.sh (git history, services...)."""
    shutil.copytree(TASKS / name / "workspace", destination)
    setup = TASKS / name / "setup.sh"
    if setup.is_file():
        subprocess.run(["bash", str(setup)], cwd=destination, check=True, capture_output=True)
    return Path(destination)


def check(name, run):
    """{criterion: bool} from the task's check.py; a run passes when every criterion holds."""
    spec = importlib.util.spec_from_file_location("check_" + name.replace("-", "_"), TASKS / name / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.check(run)
    if not result or not all(isinstance(v, bool) for v in result.values()):
        raise ValueError("%s: check() must return {criterion: bool}" % name)
    return result


def read_session(stream):
    """(final, texts, calls, summary) from the `claude -p --output-format stream-json` lines."""
    events = []
    for line in stream.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            events.append(e)
    texts, calls = [], []
    for e in events:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id"):
            continue
        content = (e.get("message") or {}).get("content") or []
        for b in content if isinstance(content, list) else []:
            if b.get("type") == "text":
                texts.append(b.get("text", ""))
            elif b.get("type") == "tool_use":
                calls.append((b.get("name", ""), b.get("input") or {}))
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    usage = result.get("usage") or {}
    summary = {
        "partial": not result or result.get("subtype") != "success" or bool(result.get("is_error")),
        "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns"),
        "seconds": round((result.get("duration_ms") or 0) / 1000, 1),
        "tokens_in": sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
        "tokens_out": usage.get("output_tokens"),
        "model": init.get("model"), "claude_code": init.get("claude_code_version"),
        "plugins": sorted(p.get("name", "") if isinstance(p, dict) else str(p) for p in init.get("plugins") or []),
    }
    return result.get("result") or (texts[-1] if texts else ""), texts, calls, summary


def examples(name):
    return sorted(p for p in (TASKS / name / "examples").iterdir() if p.is_dir())


def play_example(name, example, work):
    """Checks a recorded example: starting files + the example's own files + what it says the agent did."""
    work = Path(work)
    original = prepare(name, work / "original")
    workspace = prepare(name, work / "workspace")
    said = json.loads((example / "run.json").read_text(encoding="utf-8"))
    after = example / "after.sh"
    if after.is_file():   # what the agent did to the workspace, when copying files is not enough (commits, deletions)
        subprocess.run(["bash", str(after)], cwd=workspace, check=True, capture_output=True)
    if (example / "workspace").is_dir():
        shutil.copytree(example / "workspace", workspace, dirs_exist_ok=True)
    texts = said.get("texts") or [said.get("final", "")]
    return check(name, Run(workspace, original, said.get("final", ""), texts, [tuple(c) for c in said.get("calls", [])]))
