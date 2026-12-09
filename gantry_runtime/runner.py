"""One local run directory owns one input snapshot and its attempt history."""
import fcntl
import json
import subprocess
from pathlib import Path

from . import adapter

STATE = Path(".gantry/state.json")
SCHEMA = "gantry.local-run.v1"


def prepare(source, workspace):
    identifier, fasta = adapter.read_fasta(source)
    workspace.mkdir(parents=True)  # Never overwrite an earlier preparation.
    (workspace / "input.fasta").write_text(fasta, encoding="ascii")
    return identifier


def load(root):
    path = root / STATE
    if not path.is_file():
        raise ValueError(f"no Gantry run ledger at {path}")
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("schema") != SCHEMA:
        raise ValueError(f"unsupported run ledger at {path}")
    return state


def save(root, state):
    path = root / STATE
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def run(method, workspace, root, preview):
    method = adapter.resolve(method)
    identifier, fasta = adapter.read_fasta(workspace / "input.fasta")
    root = root.resolve()
    try:
        root.mkdir(parents=True)
    except FileExistsError:
        load(root)  # Do not adopt an unrelated directory.
        fresh = False
    else:
        (root / ".gantry").mkdir()
        fresh = True

    with (root / ".gantry/lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f"another Gantry process owns {root}") from None

        snapshot = root / ".gantry/input.fasta"
        if fresh:
            snapshot.write_text(fasta, encoding="ascii")
            state = dict(schema=SCHEMA, task=identifier, method=method, state="planned",
                         attempts=[], coordinates=[])
        else:
            state = load(root)
            if state["method"] != method or snapshot.read_text(encoding="ascii") != fasta:
                raise ValueError("method or input differs from the run snapshot; use a new output")
            if state["state"] not in {"planned", "failed"}:
                raise ValueError(f"run is {state['state']}; inspect it with gantry status")

        number = len(state["attempts"]) + 1
        directory = Path("attempts") / str(number)
        argv = adapter.command(directory)
        plan = dict(task=identifier, method=method, host="local", device="cpu", argv=argv)
        if preview:
            state["plan"] = plan
            save(root, state)
            return plan

        log = directory / "adapter.log"
        attempt = dict(number=number, argv=argv, log=str(log), state="running")
        state["attempts"].append(attempt)
        state.update(plan=plan, state="running")
        save(root, state)
        try:
            (root / directory).mkdir(parents=True)
            with (root / log).open("wb") as stream:
                if argv[0] == adapter.EXECUTABLE:
                    raise FileNotFoundError(f"{adapter.EXECUTABLE} not found on PATH")
                result = subprocess.run(argv, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
            attempt["returncode"] = result.returncode
            if result.returncode:
                raise ValueError(f"adapter exited {result.returncode}; see {log}")
            path = adapter.coordinate(root, directory, identifier)
        except (ValueError, OSError) as exc:
            attempt.update(state="failed", error=str(exc))
            state["state"] = "failed"
            save(root, state)
            raise
        attempt["state"] = state["state"] = "succeeded"
        state["coordinates"] = [path]
        save(root, state)
        return plan


def status(root, details):
    state = load(root)
    report = {key: state[key] for key in ("method", "task", "state")}
    report["attempt_count"] = len(state["attempts"])
    if details:
        report.update(plan=state["plan"], attempts=state["attempts"])
    return report


def catalog(root):
    state = load(root)
    return [dict(task=state["task"], method=state["method"], path=path)
            for path in state["coordinates"] if (root / path).is_file()]
