import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "plugins/moct/skills/moct/scripts"), str(ROOT / "tools")]
import setup_moct as setup
from compare_usage import compare
from stages import next_wave


def stage(name, needs=(), read=False):
    return {"id": name, "task": name, "output": name + ".json", "check": "Check against source",
            "inputs": ["stock"] if not needs else [], "needs": list(needs),
            "requires": ["text"], "parallel_read": read}


class StageTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"goal": "Count stock", "keep": ["zero differs from null"],
                     "sources": {"stock": "0, null", "elsewhere": "unrelated"},
                     "current": "chat", "agents_available": True, "options": [
                         {"id": "chat", "capabilities": ["text"], "cost": {"amount": 4, "unit": "credits"}},
                         {"id": "worker", "capabilities": ["text"], "cost": {"amount": 1, "unit": "credits"}}],
                     "stages": [stage("read"), stage("build", ["read"]), stage("verify", ["build"])]}

    def test_supervisor_selects_per_stage_even_with_a_whole_task_option(self):
        for coordinator in ("gpt-6.2-astra", "gpt-6.2-sol"):
            self.plan["current"] = coordinator
            self.plan["options"][0].update(id=coordinator, capabilities=["text", "judgment"])
            whole = stage("whole")
            whole["requires"] = ["judgment"]
            first = stage("read")
            second = stage("judge", ["read"])
            second["requires"] = ["judgment"]
            self.plan.update(direct=whole, stages=[first], accepted={})
            self.assertEqual(next_wave(self.plan)["ready"][0]["model"], "worker")
            self.plan["stages"] = [first, second]
            self.assertEqual(next_wave(self.plan)["ready"][0]["model"], "worker")
            self.plan["accepted"] = {"read": {"result": "counts", "evidence": "verified"}}
            self.assertEqual(next_wave(self.plan)["ready"][0]["model"], coordinator)

    def test_scoped_delivery_and_acceptance(self):
        first, = next_wave(self.plan)["ready"]
        self.assertEqual((first["stage"], first["model"], first["route"]), ("read", "worker", "agent"))
        self.assertEqual(first["packet"]["inputs"], {"stock": "0, null"})
        self.plan["accepted"] = {"read": {"result": "counts.json", "evidence": "null retained", "notes": "private scratch"}}
        second, = next_wave(self.plan)["ready"]
        self.assertEqual(second["stage"], "build")
        self.assertEqual(second["packet"]["inputs"], {})
        self.assertNotIn("private scratch", str(second["packet"]))
        self.assertIn("null retained", str(second["packet"]))
        self.plan["accepted"]["build"] = {"result": "summary", "evidence": "totals checked"}
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "verify")
        self.plan["invalidated"] = ["read"]
        self.assertEqual([s["stage"] for s in next_wave(self.plan)["ready"]], ["read"])

    def test_parallel_reads_are_bounded_and_writes_are_serial(self):
        self.plan["stages"] = [stage("a", read=True), stage("b", read=True), stage("c", read=True), stage("write")]
        self.assertEqual([s["stage"] for s in next_wave(self.plan)["ready"]], ["a", "b"])
        self.plan["agents_available"] = False
        ready, = next_wave(self.plan)["ready"]
        self.assertEqual(ready["route"], "manual")

    def test_choose_single_pass_when_split_cannot_pay_for_itself(self):
        self.plan.update(direct=stage("whole"), token_estimate={"direct": 4000, "staged": 3500})
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "whole")
        self.plan["token_estimate"]["staged"] = 3200
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "read")
        self.plan["token_estimate"]["staged"] = 4100
        self.plan["direct"]["requires"] = ["vision"]
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "read")

    def test_missing_estimates_prefer_feasible_whole_task(self):
        self.plan["direct"] = stage("whole")
        self.assertEqual(next_wave(self.plan)["strategy"], "direct")
        self.plan["direct"]["requires"] = ["vision"]
        self.assertEqual(next_wave(self.plan)["strategy"], "stages")

    def test_direct_completion_and_correction_keep_the_selected_route(self):
        self.plan.update(direct=stage("whole"), token_estimate={"direct": 1000, "staged": 900})
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "whole")
        self.plan["accepted"] = {"whole": {"result": "stock.json", "evidence": "Two rows matched"}}
        self.assertEqual(next_wave(self.plan)["status"], "verify_final")
        self.plan["invalidated"] = ["whole"]
        self.assertEqual(next_wave(self.plan)["ready"][0]["stage"], "whole")
        self.plan["direct"]["id"] = "read"
        with self.assertRaises(ValueError):
            next_wave(self.plan)

    def test_bad_dependencies_ineligible_models_and_missing_evidence(self):
        self.plan["stages"][0]["needs"] = ["verify"]
        with self.assertRaises(ValueError):
            next_wave(self.plan)
        self.plan["stages"][0]["needs"] = []
        self.plan["stages"][0]["requires"] = ["vision"]
        self.assertEqual(next_wave(self.plan)["status"], "blocked")
        self.plan["accepted"] = {"read": {"result": "x", "evidence": ""}}
        with self.assertRaises(ValueError):
            next_wave(self.plan)

    def test_actual_usage_includes_retries_requires_same_quality(self):
        run = {"task": "stock", "conditions": "same chat model and tools", "complete_usage": True,
               "calls": [{"input_tokens": 70, "cached_input_tokens": 30, "output_tokens": 30}],
               "checks": {"preserved unknown": True}}
        other = dict(run, calls=[{"input_tokens": 30, "output_tokens": 5}, {"input_tokens": 35, "output_tokens": 5}])
        self.assertTrue(compare(run, other)["met_20_percent_target"])
        other["checks"] = {"preserved unknown": False}
        self.assertFalse(compare(run, other)["met_20_percent_target"])
        with self.assertRaises(ValueError):
            compare(run, dict(other, complete_usage=False))

    def test_portable_installed_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            for target, folder in (("deepseek", ".dsh"), ("kimi", ".kimi-code")):
                setup.install(target, tmp)
                script = Path(tmp) / folder / "skills/moct/scripts/stages.py"
                proc = subprocess.run([sys.executable, str(script)], input=json.dumps(self.plan),
                                      capture_output=True, text=True, check=True)
                self.assertEqual(json.loads(proc.stdout)["ready"][0]["stage"], "read")
                self.assertEqual(setup.install(target, tmp)[1], "already installed")


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="moct test space ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.git = self.home / "git marketplace"
        self.catalog = self.home / setup.MARKET
        self.catalog.parent.mkdir(parents=True)
        self.source = {"sourceType": "git", "source": setup.REPO}
        (self.git / setup.MANIFEST).parent.mkdir(parents=True)
        (self.git / setup.MANIFEST).write_text('{"version":"2.0.0"}')
        self.git_ready = False
        self.installed_version = "2.0.0"

    def run_cli(self, command, *args):
        if command == "marketplace" and args == ("list",):
            rows = [{"name": "moct", "root": str(self.home)}] if self.catalog.exists() else []
            if self.git_ready:
                rows.append({"name": "moct", "root": str(self.git), "marketplaceSource": self.source})
            return {"marketplaces": rows}
        if command == "marketplace" and args in (("add", setup.REPO), ("upgrade", "moct")):
            self.git_ready = True
            return {}
        if command == "add" and args == ("moct@moct",):
            return {}
        if command == "list" and args == ("--marketplace", "moct"):
            return {"installed": [{"installed": True, "enabled": True, "version": self.installed_version,
                                   "pluginId": "moct@moct", "marketplaceSource": self.source}]}
        self.fail((command, args))

    def legacy(self, mixed=False):
        items = [{"name": "moct", "source": {"source": "local", "path": "./.codex/plugins/moct"}}]
        if mixed:
            items.append({"name": "another"})
        self.catalog.write_text(json.dumps({"name": "moct", "plugins": items}))

    def go(self):
        with contextlib.redirect_stdout(io.StringIO()):
            setup.git_install(self.run_cli, self.home, "2.0.0", lambda question: True)

    def test_new_install_and_repeat(self):
        self.go()
        self.go()
        self.assertTrue(self.git_ready)
        self.assertEqual(list(self.catalog.parent.glob("moct-backup-*")), [])

    def test_home_catalog_is_backed_up_before_switch(self):
        self.legacy()
        original = self.catalog.read_bytes()
        self.go()
        self.assertFalse(self.catalog.exists())
        backup, = self.catalog.parent.glob("moct-backup-*/marketplace.json")
        self.assertEqual(backup.read_bytes(), original)

    def test_wrong_version_restores_catalog_and_mixed_catalog_survives(self):
        self.legacy()
        self.installed_version = "1.4.0"
        with self.assertRaises(ValueError):
            self.go()
        self.assertTrue(self.catalog.is_file())
        self.legacy(mixed=True)
        original = self.catalog.read_bytes()
        with self.assertRaises(ValueError):
            self.go()
        self.assertEqual(self.catalog.read_bytes(), original)

    @unittest.skipUnless(os.name == "nt" or sys.platform == "darwin", "native launcher on macOS and Windows")
    def test_native_launcher_installs_in_path_with_spaces_and_unicode(self):
        target = self.home / "Skills folder пример"
        env = dict(os.environ, DSH_HOME=str(target), PYTHONDONTWRITEBYTECODE="1")
        command = (["cmd.exe", "/d", "/c", "Install-Windows.cmd"] if os.name == "nt"
                   else ["./install.command"]) + ["--target", "deepseek"]
        for _ in range(2):
            proc = subprocess.run(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stdout)
        helper = Path("scripts/stages.py")
        self.assertEqual((target / "skills/moct" / helper).read_bytes(),
                         (ROOT / "plugins/moct/skills/moct" / helper).read_bytes())

    def test_desktop_link_encodes_the_extracted_catalog(self):
        self.legacy()
        url = urlparse(setup.local_link(self.home))
        self.assertEqual((url.scheme, url.netloc, url.path), ("codex", "plugins", "/moct"))
        self.assertEqual(parse_qs(url.query)["marketplacePath"], [str(self.catalog.resolve())])

    def test_click_target_upgrade_keeps_previous_skill_outside_discovery(self):
        with patch.dict(os.environ, {"DSH_HOME": str(self.home)}), patch.object(setup, "yes", return_value=True):
            dest, _ = setup.install_client("deepseek")
            (dest / "my-notes").write_text("keep")
            with contextlib.redirect_stdout(io.StringIO()):
                setup.install_client("deepseek")
            self.assertFalse((dest / "my-notes").exists())
            backup, = self.home.glob("moct-backup-*/moct/my-notes")
            self.assertEqual(backup.read_text(), "keep")
