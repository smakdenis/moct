"""Use Codex's own turn records for metering and for a bounded premium retry."""
import hashlib
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shlex
import sqlite3
import tempfile
import time

from inspect_run import footer, inspect, local_database, model_shares, receipt_file, receipt_link
from paired_usage import matched_pair


LOG_ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, KeyError, UnicodeError)
MARKER = re.compile(r"moct-report/(ru|en)/(inline|event)")
STRICT = re.compile(r"(?:\b(?:only|только)\s+(?:valid\s+|валидный\s+)?(?:json|yaml|csv|xml|код|промпт|блок|число|ответ)|"
                    r"\b(?:json|csv|yaml|xml|code|prompt)\s+only\b|строго\s+в\s+формате|exactly\s+(?:one|this))", re.I)


def transcript(payload):
    with closing(sqlite3.connect(local_database().resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        row = db.execute("SELECT rollout_path FROM threads WHERE id=?", (payload["session_id"],)).fetchone()
    if not row:
        raise ValueError("No coordinator session")
    return Path(row[0])


def parent_turn(payload):
    """Resolve the native parent and owning turn for a worker attempting another dispatch."""
    try:
        with closing(sqlite3.connect(local_database().resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
            row = db.execute("SELECT e.parent_thread_id,t.rollout_path FROM thread_spawn_edges e "
                             "JOIN threads t ON t.id=e.child_thread_id WHERE t.id=?", (payload["session_id"],)).fetchone()
        if row:
            with Path(row[1]).open(encoding="utf-8") as stream:
                for line in stream:
                    if '"turn_context"' in line[:100]:
                        entry = json.loads(line)
                        if entry["type"] == "turn_context" and entry["payload"].get("turn_id") == payload.get("turn_id"):
                            return row[0], entry["payload"].get("root_turn_id")
    except LOG_ERRORS:
        pass
    return None


def read_marker(payload):
    """Find the hook's own developer message in this turn, including read-only requests."""
    filename = payload.get("transcript_path")
    if not filename or not payload.get("turn_id"):
        return None
    with Path(filename).open("rb") as stream:
        pos = stream.seek(0, os.SEEK_END)
        tail = b""
        marker = None
        while pos:
            size = min(pos, 65536)
            pos -= size
            stream.seek(pos)
            lines = (stream.read(size) + tail).split(b"\n")
            tail = lines.pop(0) if pos else b""
            for line in reversed(lines):
                if b"turn_context" not in line and b"moct-report/" not in line:
                    continue
                entry = json.loads(line)
                data = entry["payload"]
                if entry["type"] == "turn_context":
                    return marker if data.get("turn_id") == payload["turn_id"] else None
                if entry["type"] == "response_item" and data.get("role") == "developer":
                    for part in data.get("content", []):
                        value = part.get("text", "")
                        match = MARKER.search(value) if value.startswith("moct: ") else None
                        if match:
                            marker = match.groups()
    return None


def save_receipt(path, line):
    path.parent.mkdir(mode=0o700, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        return
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(line + "\n")
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def usage_at_stop(payload, language, inline, receipt=None):
    message = payload.get("last_assistant_message") or ""
    shares = None
    rows = []
    metered = False
    issued = []
    try:
        # The response usage may still be flushing when Stop first sees the final text.
        for delay in (0, 0.06, 0.18):
            if delay:
                time.sleep(delay)
            rows = inspect(payload["session_id"], local_database(), current=True,
                           turn_id=payload["turn_id"], details=True)
            turn = rows[0]["turns"][payload["turn_id"]]
            shares = model_shares(rows)
            issued = turn.get("footers", [])
            metered = bool(turn.get("final_metered") and turn.get("final_text", "").strip() == message.strip())
            if metered:
                break
    except ValueError as error:
        if ("incomplete worker/model usage" in str(error) and not payload.get("stop_hook_active")
                and any(r["role"] == "worker" and
                     any(not t["completed"] for t in r["turns"].values()) for r in rows)):
            return {"decision": "block", "reason":
                    "moct: an existing worker is still running. Wait for its actual completion, "
                    "verify the deliverable, then return the full answer and measured footer once. Do not start another worker."}
        shares = None
    except LOG_ERRORS:
        shares = None
    comparison = None
    if shares and metered and payload.get("cwd"):
        comparison = matched_pair(Path(payload["cwd"]) / ".moct-comparison.json", local_database(),
                                  payload["session_id"], payload["turn_id"], shares["total_tokens"])
    line = footer(shares, language, final=metered, comparison=comparison)
    copied = bool(issued and message.rstrip().endswith(issued[-1]) and shares
                  and all(f" · {row['model']} " in issued[-1] for row in shares["models"]))
    if inline and message.strip() and shares and not payload.get("stop_hook_active") and not copied:
        # Use the measured checkpoint. A second inference can never quote its own final cost.
        return {"decision": "block", "reason":
                "moct: Return the complete answer once more and append this exact measured line last. "
                "No tools or further work.\n" + footer(shares, language, link=receipt)}
    if receipt is not None:
        try:
            save_receipt(receipt, line)
        except OSError:
            pass  # The native notice still carries the measured result.
    return {"systemMessage": line}


def model_family(model, family):
    return isinstance(model, str) and re.search(r"(?:^|[/._-])" + family + r"(?:$|[/._-])", model, re.I) is not None


def acceptance_command(item):
    """Identify a repeatable, standalone acceptance command from native completion metadata."""
    argv = item.get("command")
    if not isinstance(argv, list) or not argv or not all(isinstance(s, str) for s in argv):
        return None
    exe = re.split(r"[/\\]", argv[0])[-1].lower().removesuffix(".exe")
    if exe in {"sh", "bash", "zsh", "fish", "cmd", "powershell", "pwsh"}:
        if len(argv) < 3 or argv[-2].lower() not in {"-lc", "-c", "/c", "-command"}:
            return None
        if re.search(r"[\r\n;&|<>$`]", argv[-1]):
            return None
        try:
            argv = shlex.split(argv[-1], posix=exe not in {"cmd", "powershell", "pwsh"})
        except ValueError:
            return None
    if not argv:
        return None
    args = [re.split(r"[/\\]", s.strip("\"'"))[-1].lower() for s in argv]
    runner = args[0].removesuffix(".exe")
    check_name = re.compile(r"(?:^|[_.-])(?:check|test|verify|grade|accept)(?:[_.-]|$)")
    runners = {"py", "node", "bash", "sh", "pwsh", "powershell", "ruby", "npm", "npx", "yarn", "pnpm",
               "cargo", "go", "make", "dotnet", "bundle", "uv", "tox"}
    known_runner = runner in runners or re.fullmatch(r"python(?:[0-9.]*)", runner)
    test_arg = any(arg in {"pytest", "unittest", "test", "check", "verify", "check-all", "--test"}
                   or ("." in arg and check_name.search(arg)) for arg in args[1:])
    direct = runner in {"pytest", "ctest", "vitest", "jest"} or ("." in runner and check_name.search(runner))
    if not direct and not (known_runner and test_arg):
        return None
    return (item.get("cwd"), tuple(argv))


def failed_check(item):
    failure = (item.get("aggregated_output") or "").lower()
    prereqs = ("command not found", "permission denied", "operation not permitted", "no such file or directory",
               "can't open file", "modulenotfounderror", "not recognized as", "could not resolve host")
    return (item.get("status") == "failed" and item.get("exit_code") in (1, 2, 124)
            and not any(reason in failure for reason in prereqs))


def sol_failure(payload, stage, require_active=False):
    """Bind the same check, cwd, Sol child and completion to the current native turn."""
    last_check = None
    original = None
    child = None
    finished_at = None
    failed_again = False
    latest = None
    deadline = time.monotonic() + 2.0
    with transcript(payload).open(encoding="utf-8") as stream:
        for line in stream:
            if time.monotonic() > deadline:
                return False
            if not line.endswith("\n"):
                break
            if require_active and '"turn_context"' in line[:100]:
                latest = json.loads(line)["payload"].get("turn_id")
            if require_active and '"task_complete"' in line[:180]:
                if json.loads(line)["payload"].get("turn_id") == payload["turn_id"]:
                    return False
            if '"item_completed"' not in line[:180]:
                continue
            entry = json.loads(line)
            data = entry["payload"]
            if (entry["type"] != "event_msg" or data.get("type") != "item_completed"
                    or data.get("thread_id") != payload["session_id"] or data.get("turn_id") != payload["turn_id"]):
                continue
            item = data.get("item", {})
            if item.get("type") == "CommandExecution":
                key = acceptance_command(item)
                if key:
                    failed = failed_check(item)
                    last_check = key if failed else None
                    if finished_at is not None and key == original:
                        failed_again = failed and (data.get("started_at_ms") or 0) >= finished_at
            elif item.get("type") == "SubAgentActivity":
                name = (item.get("agent_path") or "").rsplit("/", 1)[-1]
                if item.get("kind") == "started" and name == "astra_" + stage and model_family(item.get("model"), "astra"):
                    return False
                if name != stage:
                    continue
                if item.get("kind") == "started" and model_family(item.get("model"), "sol"):
                    child, original = item.get("agent_thread_id"), last_check
                    finished_at = None
                    failed_again = False
                elif child and item.get("kind") == "completed" and item.get("agent_thread_id") == child:
                    finished_at = data.get("completed_at_ms")
    return bool(original and finished_at is not None and failed_again and
                (not require_active or latest == payload["turn_id"]))


def claim_astra(payload, data_dir, stage):
    if not data_dir or not re.fullmatch(r"[a-z0-9_]{1,60}", stage):
        return False
    try:
        if not sol_failure(payload, stage):
            return False
        key = "\n".join((payload["session_id"], payload["turn_id"], stage))
        ticket = Path(data_dir) / "handoffs" / (hashlib.sha256(key.encode()).hexdigest() + ".astra")
        # One paid dispatch per failed stage, even when two tool requests arrive together.
        with ticket.open("x", encoding="utf-8") as stream:
            stream.write(stage + "\n")
        return True
    except LOG_ERRORS:
        return False
