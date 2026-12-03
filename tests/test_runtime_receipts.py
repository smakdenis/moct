import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from test_prompt_trigger import trigger
from test_run_usage import turn

runtime = trigger.runtime_checks


class RuntimeChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.log = self.folder / "root.jsonl"
        self.db = self.folder / "state.sqlite"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE threads(id TEXT, rollout_path TEXT)")
            db.execute("CREATE TABLE thread_spawn_edges(parent_thread_id TEXT, child_thread_id TEXT)")
            db.execute("INSERT INTO threads VALUES ('root', ?)", (str(self.log),))
        local = patch.object(runtime, "local_database", return_value=self.db)
        local.start()
        self.addCleanup(local.stop)
        self.base = dict(session_id="root", turn_id="now", model="gpt-6-luna", cwd=str(self.folder),
                         transcript_path=str(self.log))
        self.write([])

    def write(self, records):
        self.log.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    def event(self, name, **data):
        return trigger.hook(dict(self.base, hook_event_name=name, **data), self.folder)

    def route(self, model="gpt-6.2-astra", name="astra_cash"):
        return self.event("PreToolUse", tool_name="spawn_agent",
                          tool_input=dict(model=model, fork_turns="none", task_name=name))

    def activity(self, item, start, end=None, turn_id="now"):
        return {"type": "event_msg", "payload": dict(type="item_completed", turn_id=turn_id, thread_id="root",
                started_at_ms=start, completed_at_ms=end or start, item=item)}

    def run_check(self, start, code=1, command="python3 -B check_till.py", end=None):
        return self.activity(dict(type="CommandExecution", command=["/bin/sh", "-c", command], cwd="here",
                                  status="failed" if code else "completed", exit_code=code,
                                  aggregated_output="amount check failed" if code else "all passed"), start, end)

    def sol(self, kind, when, model=None):
        return self.activity(dict(type="SubAgentActivity", kind=kind, agent_path="/root/cash",
                                  agent_thread_id="worker", model=model), when)

    def test_premium_requires_same_failed_check_after_a_finished_sol_on_the_same_stage(self):
        self.event("UserPromptSubmit", prompt="Мост, закончи кассовый расчёт")
        started = self.sol("started", 20, "gpt-6.2-sol")
        finished = self.sol("completed", 30)
        run = [self.run_check(10), started, finished, self.run_check(40)]
        for records in [[], run[:-1], [*run, self.run_check(50, 0)], [*run[:3], self.run_check(40, command="git status")],
                        [*run[:3], self.run_check(25, end=45)], [*run[:3], self.run_check(40, command="pytest test_other.py")],
                        [run[0], self.sol("started", 20, "gpt-6-luna"), *run[2:]]]:
            with self.subTest(records=records):
                self.write(records)
                self.assertEqual(self.route()["hookSpecificOutput"]["permissionDecision"], "deny")
        self.write(run)
        self.assertIn("deny", str(self.route(name="astra_other_stage")))
        policy = self.folder / "confirm-models.txt"
        for setting in ("gpt-*-astra", "after-sol gpt-*-astra\ngpt-6.2-astra", "bad rule !!!"):
            policy.write_text(setting, encoding="utf-8")
            self.assertIn("deny", str(self.route()))
        policy.write_text("after-sol gpt-*-astra", encoding="utf-8")
        self.assertTrue(trigger.needs_model_confirmation(self.folder, "gpt-6.2-astra"))
        self.assertEqual(self.route(), {})
        self.assertIn("deny", str(self.route()))

    def test_footer_includes_final_generation_and_only_one_correction(self):
        submit = self.event("UserPromptSubmit", prompt="Мост, сверь кассу")
        self.assertIn("--footer --lang ru", str(submit))
        records = turn("root", "now", "now", "gpt-6-luna", 90, 10, complete=False)
        final = {"type": "response_item", "payload": {"type": "message", "role": "assistant", "phase": "final_answer",
                 "content": [{"type": "output_text", "text": "OK"}]}}
        self.write([records[0], final, records[1]])
        retry = self.event("Stop", last_assistant_message="OK")
        self.assertEqual(retry["decision"], "block")
        self.assertIn("gpt-6-luna 100 (100.00%)", retry["reason"])
        receipt = self.event("Stop", last_assistant_message="OK", stop_hook_active=True)
        self.assertIn("итого за ход", receipt["systemMessage"])
        self.assertIn("качества не измерены", receipt["systemMessage"])
        self.assertEqual(self.event("Stop", turn_id="unrelated", last_assistant_message="OK"), {})
        self.write(records)
        self.assertNotIn("итого за ход", self.event("Stop", last_assistant_message="OK", stop_hook_active=True)["systemMessage"])

    def test_readonly_and_format_only_use_native_receipt_without_altering_output(self):
        context = self.event("UserPromptSubmit", prompt="Мост, ничего не записывай. Верни только JSON.")
        prompt = context["hookSpecificOutput"]["additionalContext"]
        records = turn("root", "now", "now", "gpt-6-luna", 90, 10)
        records.insert(1, {"type": "response_item", "payload": {"role": "developer",
            "content": [{"type": "input_text", "text": prompt}]}})
        self.write(records)
        self.assertFalse((self.folder / "handoffs").exists())
        self.assertEqual(set(self.event("Stop", last_assistant_message="{}")), {"systemMessage"})
        self.assertEqual(self.event("Stop", turn_id="other", last_assistant_message="{}"), {})

    def test_paired_score_is_pinned_to_real_completed_turns_and_identical_checks(self):
        from paired_usage import matched_pair
        other = self.folder / "base.jsonl"
        other.write_text("".join(json.dumps(r) + "\n" for r in turn("base", "old", "old", "luna", 90, 10)))
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("INSERT INTO threads VALUES ('base', ?)", (str(other),))
        file = self.folder / ".moct-comparison.json"
        first = dict(task="stock", conditions="same", checks={"zero": True, "empty": False}, thread_id="base", turn_id="old")
        second = dict(first, thread_id="root", turn_id="now", checks={"zero": True, "empty": True})
        file.write_text(json.dumps(dict(baseline=first, candidate=second)))
        result = matched_pair(file, self.db, "root", "now", 120)
        self.assertEqual((result["saved_tokens"], result["savings_percent"], result["quality_delta_pp"]), (-20, -20.0, 50.0))
        self.assertIsNone(matched_pair(file, self.db, "root", "next", 120))
        file.write_text(json.dumps(dict(baseline=first, candidate=dict(second, conditions="different"))))
        self.assertIsNone(matched_pair(file, self.db, "root", "now", 120))
