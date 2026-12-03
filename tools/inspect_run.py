"""Read the actual models and recorded usage of a persistent local Codex run."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3


def inspect(root_id, database):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        records = db.execute("""
            WITH RECURSIVE family(id) AS (
                SELECT ? UNION SELECT e.child_thread_id FROM thread_spawn_edges AS e
                JOIN family ON e.parent_thread_id = family.id
            )
            SELECT family.id, threads.rollout_path FROM family
            LEFT JOIN threads ON threads.id = family.id
        """, (root_id,)).fetchall()
    result = []
    seen = set()
    for thread, filename in records:
        if not filename:
            raise ValueError(f"No persisted session for {thread}")
        turns = {}
        with Path(filename).open(encoding="utf-8") as session:
            for line in session:
                entry = json.loads(line)
                data = entry["payload"]
                turn_id = data.get("turn_id")
                if not turn_id:
                    continue
                turn = turns.setdefault(turn_id, {"model": None, "completed": False, "calls": 0,
                                                  "input_tokens": 0, "output_tokens": 0})
                if entry["type"] == "turn_context":
                    turn.update(model=data["model"], effort=data.get("effort"))
                elif entry["type"] == "event_msg" and data.get("type") == "task_complete":
                    turn["completed"] = True
                elif entry["type"] == "token_usage_record" and data.get("thread_id") == thread:
                    response = data["response_id"]
                    if not response or response in seen:
                        continue
                    seen.add(response)
                    turn["calls"] += 1
                    for key in ("input_tokens", "output_tokens"):
                        turn[key] += data["usage"][key]
        result.append({"thread": thread, "role": "coordinator" if thread == root_id else "worker",
                       "turns": turns})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("thread_id")
    parser.add_argument("--database", type=Path,
                        default=Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "state_5.sqlite")
    args = parser.parse_args()
    try:
        rows = inspect(args.thread_id, args.database)
        print(json.dumps(rows, indent=2))
        if any(not row["turns"] or any(not t["model"] or not t["completed"] or not t["calls"]
                                       for t in row["turns"].values()) for row in rows):
            parser.exit(1, "Incomplete model, completion or usage evidence.\n")
    except (OSError, sqlite3.Error, ValueError, KeyError) as error:
        parser.exit(1, f"Could not verify this Codex run: {error}\n")
