import importlib.util
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/moct/skills/moct/scripts/inspect_run.py"
SPEC = importlib.util.spec_from_file_location("moct_run_usage", SCRIPT)
usage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(usage)


def turn(thread, turn_id, root_turn, model, input_tokens, output_tokens, complete=True):
    context = {"turn_id": turn_id, "root_turn_id": root_turn, "model": model}
    receipt = {**context, "thread_id": thread, "response_id": turn_id,
               "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens}}
    result = [{"type": "turn_context", "payload": context},
              {"type": "token_usage_record", "payload": receipt}]
    if complete:
        result.append({"type": "event_msg", "payload": {"type": "task_complete", "turn_id": turn_id}})
    return result


class CurrentUsageTests(unittest.TestCase):
    def test_latest_turn_includes_reused_worker_and_excludes_previous_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            db = directory / "state.sqlite"
            coordinator = turn("root", "old", "old", "luna", 900, 200)
            coordinator += turn("root", "now", "now", "luna", 90, 10, complete=False)
            worker = turn("child", "previous", "old", "sol", 100, 100)
            current = turn("child", "review", "now", "sol", 40, 10)
            worker += current + [current[1]]  # Same response ID reported twice.
            with closing(sqlite3.connect(db)) as connection, connection:
                connection.execute("CREATE TABLE threads(id TEXT, rollout_path TEXT)")
                connection.execute("CREATE TABLE thread_spawn_edges(parent_thread_id TEXT, child_thread_id TEXT)")
                connection.execute("INSERT INTO thread_spawn_edges VALUES ('root', 'child')")
                for thread, records in (("root", coordinator), ("child", worker)):
                    path = directory / (thread + ".jsonl")
                    path.write_text("".join(json.dumps(record) + "\n" for record in records))
                    connection.execute("INSERT INTO threads VALUES (?, ?)", (thread, str(path)))
            shares = usage.model_shares(usage.inspect("root", db, current=True))
            self.assertEqual(shares, {"scope": "before_final_answer", "total_tokens": 150, "models": [
                {"model": "luna", "tokens": 100, "percent": 66.67},
                {"model": "sol", "tokens": 50, "percent": 33.33},
            ]})
