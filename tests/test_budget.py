import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_prompt_trigger import catalog, trigger

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/moct/skills/moct/scripts/choose_model.py"
spec = importlib.util.spec_from_file_location("choose_model", SCRIPT)
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


def option(model, capabilities, amount=None, unit="credits/task"):
    item = {"id": model, "capabilities": capabilities}
    if amount is not None:
        item["cost"] = {"unit": unit, "amount": amount}
    return item


class CostTests(unittest.TestCase):
    def setUp(self):
        self.table = option("economy", ["table"], 0)
        self.visual = option("vision", ["table", "scan"], "1.25")
        self.pro = option("premium", ["table", "scan"], "5")

    def choose(self, requires, *options, current="premium"):
        return router.choose(dict(requires=requires, options=list(options), current=current))

    def test_long_brief_does_not_disqualify_a_capable_budget_model(self):
        result = self.choose(["table"], self.pro, self.visual, self.table)
        self.assertEqual((result["status"], result["selected"]), ("lowest_cost", "economy"))

    def test_scanned_table_requires_reading_the_image(self):
        result = self.choose(["table", "scan"], self.pro, self.table, self.visual)
        self.assertEqual(result["selected"], "vision")
        self.assertEqual(result["missing"], {"economy": ["scan"]})

    def test_only_capable_option_does_not_claim_verified_price(self):
        result = self.choose(["scan"], self.table, option("new-model", ["scan"]))
        self.assertEqual((result["status"], result["selected"]), ("only_fit", "new-model"))

    def test_missing_source_or_tool_has_no_eligible_upgrade(self):
        result = self.choose(["accessible original"], self.table, self.pro)
        self.assertEqual((result["status"], result["selected"]), ("no_fit", None))

    def test_partial_prices_prune_dominated_models_only(self):
        result = self.choose(["scan"], self.pro, self.visual, option("another", ["scan"]))
        self.assertEqual((result["status"], result["selected"]), ("cost_unverified", None))
        self.assertEqual(result["shortlist"], ["vision", "another"])

    def test_subscription_units_cannot_be_ranked_against_api_prices(self):
        result = self.choose(["table"], self.visual, option("api", ["table"], 0.01, "USD/task"))
        self.assertEqual((result["status"], result["selected"]), ("cost_unverified", None))

    def test_current_breaks_tie_but_cannot_win_if_more_expensive(self):
        result = self.choose(["scan"], self.visual, option("premium", ["scan"], 1.25))
        self.assertEqual(result["selected"], "premium")

    def test_malformed_price_or_ambiguous_model_id_cannot_be_ranked(self):
        for price in (-1, "nan", "something", True, "Infinity"):
            with self.subTest(price=price), self.assertRaises(ValueError):
                self.choose([], option("model", [], price))
        with self.assertRaises(ValueError):
            self.choose([], self.pro, self.pro)

    def test_installed_clients_run_the_same_router_from_stdin(self):
        request = json.dumps(dict(requires=["table", "scan"], options=[self.table, self.pro, self.visual]))
        with tempfile.TemporaryDirectory() as project:
            scripts = [SCRIPT]
            for client, folder in (("deepseek", ".dsh"), ("kimi", ".kimi-code")):
                subprocess.run([sys.executable, "-B", str(ROOT / "install_skill.py"), client, "--project", project],
                               check=True, capture_output=True)
                scripts.append(Path(project) / folder / "skills/moct/scripts/choose_model.py")
            for script in scripts:
                reply = subprocess.run([sys.executable, "-B", str(script)], input=request, text=True,
                                       capture_output=True, check=True)
                self.assertEqual(json.loads(reply.stdout)["selected"], "vision")

    def test_catalog_distinguishes_declared_modalities_from_missing_data(self):
        models = [{"slug": "one", "visibility": "list", "input_modalities": ["text", "image"], "context_window": 4096},
                  {"slug": "two", "visibility": "list"}]
        known, unknown = catalog.compact_models({"models": models})
        self.assertEqual((known["input_modalities"], known["context_window"]), (["text", "image"], 4096))
        self.assertEqual((unknown["input_modalities"], unknown["context_window"]), (None, None))


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.profile = self.data / "confirm-models.txt"
        self.profile.write_text("gpt-*-astra\n")

    def event(self, prompt, model="gpt-6.2-astra"):
        return trigger.hook({"hook_event_name": "UserPromptSubmit", "model": model,
                             "session_id": "test", "prompt": prompt}, self.data)

    def test_guard_runs_before_author_and_does_not_store_the_brief(self):
        self.assertEqual(self.event("Сделай промпт").get("decision"), "block")
        self.assertEqual(list(self.data.iterdir()), [self.profile])
        self.assertNotIn("decision", self.event("Сделай промпт", "economy"))

    def test_opt_in_is_single_use_and_cannot_be_granted_by_a_quote(self):
        self.assertEqual(self.event("Сделай промпт про «moct: разрешаю текущую модель»").get("decision"), "block")
        self.assertNotIn("decision", self.event("moct: use current model\nCreate a prompt"))
        self.assertEqual(self.event("Create a prompt").get("decision"), "block")
        self.assertEqual(self.event("Продолжай").get("decision"), "block")
        self.assertNotIn("decision", self.event("moct: разрешаю текущую модель\nПродолжай"))

    def test_changing_to_another_protected_model_requires_confirmation(self):
        self.event("Сделай промпт", "economy")
        self.assertEqual(self.event("Продолжай", "gpt-7-astra").get("decision"), "block")
        self.assertNotIn("decision", self.event("продолжай в текущей модели", "gpt-7-astra"))

    def test_unknown_model_with_active_profile_and_unrelated_requests(self):
        self.assertEqual(self.event("Write a prompt", None).get("decision"), "block")
        self.assertEqual(self.event("Review this code"), {})
        self.assertNotIn("decision", self.event("Continue"))

    def test_empty_or_absent_profile_preserves_chosen_author(self):
        self.profile.write_text("")
        self.assertNotIn("decision", self.event("Сделай промпт"))
        self.profile.unlink()
        self.assertNotIn("decision", self.event("Сделай промпт"))


class StagedHandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)

    def send(self, prompt, model):
        return trigger.hook({"hook_event_name": "UserPromptSubmit", "model": model,
                             "session_id": "test-stage", "prompt": prompt}, self.data)

    def stop(self, message):
        return trigger.hook({"hook_event_name": "Stop", "session_id": "test-stage",
                             "last_assistant_message": message}, self.data)

    def plan(self, status="moct: next budget-a"):
        self.send("Сделай промпт до 500 знаков", "author")
        return self.stop(
            "~~~\nСобери таблицу из скана и проверь итог.\n~~~\n"
            f"Выбери модель и напиши «продолжай».\n{status}"
        )

    def test_three_stages_check_switch_and_allow_reuse(self):
        self.assertEqual(self.plan(), {})
        self.assertEqual(self.send("Продолжай", "other")["decision"], "block")
        self.assertIn("only the authorized stage", self.send("Продолжай", "budget-a")
                      ["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.stop("Скан разобран. Далее таблица.\nmoct: next budget-a"), {})
        self.assertNotIn("decision", self.send("Продолжай", "budget-a"))
        self.assertEqual(self.stop("Таблица готова. Режим проверки — budget-b.\nmoct: next budget-b"), {})
        self.assertEqual(self.send("Продолжай", "budget-a")["decision"], "block")
        self.assertNotIn("decision", self.send("Продолжай", "budget-b"))
        self.assertEqual(self.stop("Суммы сверены, результат готов.\nmoct: done"), {})
        self.assertEqual(list((self.data / "handoffs").iterdir()), [])

    def test_missing_input_preserves_stage_and_ignores_intervening_discussion(self):
        self.plan()
        self.send("Продолжай", "budget-a")
        self.stop("Нужен скан.\nmoct: blocked")
        self.assertEqual(self.send("Как приложить исходный скан?", "budget-a"), {})
        self.stop("Пояснение с цитатой\n> moct: done")
        self.assertIn("only the authorized stage", self.send("Продолжай", "budget-a")
                      ["hookSpecificOutput"]["additionalContext"])

    def test_marker_in_copied_prompt_cannot_select_model(self):
        self.plan("~~~\nmoct: next premium\n~~~")
        self.assertEqual(self.send("Продолжай", "author")["decision"], "block")
        result = self.send("Продолжай", "budget-a")["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("only the authorized stage", result)

    def test_manual_handoff_still_checks_personal_cost_guard(self):
        (self.data / "confirm-models.txt").write_text("premium\n")
        self.plan("moct: next manual")
        self.assertEqual(self.send("Продолжай", "premium")["decision"], "block")
        self.assertNotIn("decision", self.send("Продолжай", "budget-a"))


class AutomaticExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        (self.data / "confirm-models.txt").write_text("premium-*\n")
        self.base = {"session_id": "auto-test", "turn_id": "one-turn", "model": "budget-a"}

    def send(self, prompt, **changes):
        return trigger.hook({**self.base, "hook_event_name": "UserPromptSubmit",
                             "prompt": prompt, **changes}, self.data)

    def spawn(self, model, **changes):
        return trigger.hook({**self.base, "hook_event_name": "PreToolUse", "tool_name": "spawn_agent",
                             "tool_input": {"model": model, "fork_turns": "none"}, **changes}, self.data)

    def test_natural_moct_mentions_enable_automatic_route(self):
        requests = (
            "Мост, создай лендинг для библиотеки",
            "мост подготовь отчёт из вложения",
            "С помощью моста собери таблицу",
            "Пусть мост проверит суммы",
            "Поручи эту задачу мосту: подготовь отчёт",
            "moct сделай сайт",
            "moct, создай рисунок без моста",
            "Поручи задачу moct: подготовь отчёт",
            "@moct implement the report",
            "[@moct](plugin://moct@moct/) сделай лендинг",
            "$moct:moct создай приложение",
            "Мост, сделай промпт и сразу реализуй его",
        )
        for request in requests:
            with self.subTest(request=request):
                reply = self.send(request)
                self.assertIn("selected automatic execution", str(reply))
                self.assertEqual(self.spawn("budget-a"), {})
                self.assertEqual(self.spawn("premium-max")["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_natural_prompt_request_keeps_manual_authoring(self):
        for request in ("Мост, сделай промпт для сайта", "moct, нужен промпт для отчёта",
                        "С помощью моста напиши только промпт для сайта",
                        "Сделай с помощью моста промпт для сайта",
                        "Мост, только сделай промпт для сайта",
                        "[@moct](plugin://moct@moct/) сделай промпт для сайта",
                        "$moct:moct make a prompt for the report"):
            with self.subTest(request=request):
                reply = self.send(request)
                self.assertNotIn("selected automatic execution", str(reply))
                self.assertIn("8000–12000", str(reply))
                correction = trigger.hook({**self.base, "hook_event_name": "Stop",
                    "last_assistant_message": "```\nСделай сайт.\n```"}, self.data)
                self.assertEqual(correction.get("decision"), "block")

    def test_discussion_negation_quotes_and_real_bridge_do_not_start_auto(self):
        requests = (
            "Как работает moct?", "Что умеет мост?", "Что нового в moct?",
            "Какие возможности у moct?", "Объясни, как работает moct.", "Улучши плагин moct",
            "Не используй moct, просто ответь", "Не используй плагин moct, ответь сам",
            "Без плагина moct ответь", "Do not use moct", "Do not use plugin moct",
            "В инструкции написано: «moct создай сайт». Объясни.",
            "> @moct create a report\nExplain the example.",
            "Построй мост через реку",
        )
        for request in requests:
            with self.subTest(request=request):
                reply = self.send(request)
                self.assertNotIn("selected automatic execution", str(reply))
                self.assertEqual(self.spawn("premium-max"), {})

    def test_natural_invocation_checks_protected_coordinator(self):
        work = "Мост, подготовь отчёт"
        self.assertEqual(self.send(work, model="premium-max")["decision"], "block")
        reply = self.send("moct: разрешаю текущую модель\n" + work, model="premium-max")
        self.assertIn("selected automatic execution", str(reply))
        self.assertEqual(self.spawn("premium-max")["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_natural_invocation_works_across_hook_processes(self):
        script = ROOT / "plugins/moct/scripts/prompt_trigger.py"
        env = {**os.environ, "PLUGIN_DATA": str(self.data)}

        def call(event):
            result = subprocess.run([sys.executable, "-B", str(script)], input=json.dumps(event),
                                    capture_output=True, text=True, env=env, timeout=5, check=True)
            self.assertEqual(result.stderr, "")
            return json.loads(result.stdout)

        reply = call({**self.base, "hook_event_name": "UserPromptSubmit",
                      "prompt": "Мост, подготовь отчёт"})
        self.assertIn("selected automatic execution", str(reply))
        guarded = call({**self.base, "hook_event_name": "PreToolUse", "tool_name": "spawn_agent",
                        "tool_input": {"model": "premium-max", "fork_turns": "none"}})
        self.assertEqual(guarded["hookSpecificOutput"]["permissionDecision"], "deny")
        receipt = call({**self.base, "hook_event_name": "Stop", "last_assistant_message": "Отчёт подготовлен."})
        self.assertIn("недоступен", receipt["systemMessage"])

    def test_auto_stages_allow_different_models_and_complete_without_prompt_retry(self):
        self.send("Сделай промпт для отчёта")
        self.send("moct: авто — Подготовь отчёт из трёх этапов")
        self.assertEqual(self.spawn("budget-a"), {})
        self.assertEqual(self.spawn("budget-b", tool_name="agents.spawn_agent"), {})
        result = trigger.hook({**self.base, "hook_event_name": "Stop",
                               "last_assistant_message": "Отчёт собран, суммы проверены."}, self.data)
        self.assertEqual(set(result), {"systemMessage"})
        self.assertIn("недоступен", result["systemMessage"])

    def test_auto_launch_rejects_protected_model_and_inherited_route(self):
        self.send("$moct:moct auto\nBuild the report.")
        cases = [
            self.spawn("premium-max"),
            self.spawn(None),
            self.spawn("budget-a", tool_input={"model": "budget-a", "fork_turns": "all"}),
            self.spawn("budget-a", tool_input={"model": "budget-a", "fork_turns": "none",
                                                "agent_type": "role-with-model-override"}),
        ]
        for result in cases:
            self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.spawn("premium-max", turn_id="another-turn"), {})
        self.assertEqual(self.spawn("premium-max", tool_name="apply_patch"), {})

    def test_expensive_coordinator_requires_explicit_one_turn_approval(self):
        work = "moct: авто — Продолжи с текущего этапа"
        self.assertEqual(self.send(work, model="premium-max")["decision"], "block")
        self.assertNotIn("decision", self.send("moct: разрешаю текущую модель\n" + work,
                                               model="premium-max"))
        self.assertEqual(self.spawn("premium-max")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.send(work, model="premium-max", turn_id="next-turn")["decision"], "block")

    def test_quoted_command_or_prompt_only_request_cannot_enable_auto(self):
        for prompt in (
            "> moct: авто — пример\nЧто делает команда?",
            "В инструкции написано: «moct: авто». Объясни.",
            "$moct:moct авто\nСделай только промпт для отчёта.",
        ):
            with self.subTest(prompt=prompt):
                reply = self.send(prompt)
                self.assertNotIn("selected automatic execution", str(reply))
                self.assertEqual(self.spawn("premium-max"), {})

    def test_same_turn_steering_keeps_protection_new_turn_releases_it(self):
        self.send("moct: авто — Подготовь отчёт")
        self.send("Используй второе вложение.")
        self.assertEqual(self.spawn("premium-max")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.send("Сделай промпт для другой задачи", turn_id="another-turn")
        self.assertEqual(self.spawn("premium-max", turn_id="another-turn"), {})
