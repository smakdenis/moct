#!/usr/bin/env python3
"""Offline routing hint and per-chat guard for prompt handoffs."""

from fnmatch import fnmatchcase
import hashlib
import html
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time
import unicodedata


MAX_INPUT_BYTES = 262144
MIN_PROMPT_CHARS = 6000  # Non-whitespace characters inside the executor's prompt.
SKILL = Path(__file__).resolve().parents[1] / "skills" / "moct" / "SKILL.md"
sys.dont_write_bytecode = True  # Importing helpers must not change the installed plugin's trust hash.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(SKILL.parent / "scripts"))
import runtime_checks
START = r"(?:^|[.!?;:\n])\s*(?:[-*]\s*)?"
PREFIX = (
    r"(?:(?:пожалуйста[,\s]+|давай\s+|мне\s+|нам\s+|нужно\s+|надо\s+|"
    r"хочу(?:,?\s*чтобы\s+ты)?\s+|можешь(?:\s+ли\s+ты)?\s+|"
    r"можете(?:\s+ли\s+вы)?\s+|только\s+|лишь\s+|исключительно\s+|ты\s+|вы\s+)){0,4}"
)
VERB = (
    r"(?:сделай(?:те)?|сделать|сделал|напиши(?:те)?|написать|написал|"
    r"создай(?:те)?|создать|создал|придумай(?:те)?|придумать|придумал|"
    r"подготовь(?:те)?|подготовить|составь(?:те)?|составить|"
    r"перепиши(?:те)?|переписать|доработай(?:те)?|доработать|"
    r"улучши(?:те)?|улучшить|переработай(?:те)?|переработать)"
)
SHORT_RU = (r"(?:коротк(?:ий|им|о)|кратк(?:ий|им|о)|компактн(?:ый|ым|о)|"
            r"лаконичн(?:ый|ым|о)|сжат(?:ый|ым|о)|покороче)")
SHORT_EN = r"(?:short|brief|concise|compact|terse|one[- ]line)"
MODIFIERS = (
    r"(?:\s*,?\s+(?:и\s+)?(?:пожалуйста|мне|нам|только|этот|мой|готовый|новый|точный|"
    r"сильный|творческий|креативный|технический|подробный|детальный|"
    rf"большой|длинный|разв[её]рнутый|{SHORT_RU}|"
    r"максимально|очень|более|хороший|лучший|финальный|идеальный|"
    r"качественный|профессиональный)){0,7}"
)
NOUN = r"промп?т(?:а|ы|ов|у|ом|е)?\b"
RU_REQUEST = re.compile(START + PREFIX + VERB + MODIFIERS + r"\s*,?\s+" + NOUN, re.I)
RU_NEED = re.compile(
    START + r"(?:(?:мне|нам)\s+)?(?:нужен|нужны|хочу)" + MODIFIERS + r"\s+" + NOUN,
    re.I,
)
EN_REQUEST = re.compile(
    START + r"(?:(?:please|can you|could you|i need you to)\s+)?"
    r"(?:write|create|make|draft|rewrite|improve|refine)\s+"
    rf"(?:(?:me|only|a|an|the|this|my|creative|technical|detailed|long|expanded|better|{SHORT_EN}|\d+[- ]word)\s+){{0,7}}prompts?\b",
    re.I,
)
EXPLICIT = re.compile(
    START + r"(?:используй\s+|use\s+)?\$(?:moct:)?moct(?=\s|[,:]|$)",
    re.I,
)
CONTINUE = re.compile(
    r"(?:^|[.!?;:,\n])\s*(?:[-*]\s*)?"
    r"(?:(?:пожалуйста[,\s]+|давай\s+|теперь\s+|можешь\s+|можешь\s+ли\s+ты\s+)){0,4}"
    r"(?:продолжай(?:те)?|продолжи(?:те)?|продолжаем|продолжим|реализуй(?:те)?|реализовать|"
    r"выполни(?:те)?|выполняй(?:те)?|начинай(?:те)?|начать|запускай(?:те)?|"
    r"запусти(?:те)?|поехали|continue|implement|execute|proceed)\b",
    re.I,
)
MODEL_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,79}\Z")
AUTO_COMMAND = re.compile(
    r"(?:moct:[ \t]*|\$moct:moct[ \t]+)(?:авто|auto)(?:[ \t]+[—–-][ \t]+.+)?",
    re.I,
)
MOCT_NAME = r"(?:[$@]?moct(?::moct)?|@?мост(?:а|у|ом|е)?)"
MOCT_MARKDOWN = re.compile(r"\[(?:@|\$)?moct\]\(plugin://moct@moct/?\)", re.I)
LATIN_MOCT = re.compile(r"(?<![\w-])[$@]?moct(?::moct)?(?![\w-])", re.I)
RUSSIAN_MOCT = re.compile(
    r"(?:^|[.!?;:\n])\s*(?:пожалуйста[,\s]+)?@?мост(?:а|у|ом|е)?(?=\s|[,;:—–-]|$)"
    r"|(?<!\w)@мост(?:а|у|ом|е)?\b"
    r"|\b(?:через|используй|использовать|используя|примени|попроси|попросить|пусть|"
    r"поручи|поручить|передай|с помощью|при помощи|вместе с)\s+мост(?:а|у|ом|е)?\b"
    r"|\b(?:поручи|поручить|передай|передать|отдай)\b[^.!?\n]{0,80}\bмосту\b", re.I)
MOCT_PREFIX = re.compile(
    rf"^(?:пожалуйста[,\s]+|please[,\s]+)?"
    rf"(?:(?:используй|примени|через|с помощью|при помощи|попроси|use|ask|with)\s+)?"
    rf"{MOCT_NAME}(?:[ \t]*[,;:—–-][ \t]*|[ \t]+)(?:to\s+)?", re.I)
MOCT_OPT_OUT = re.compile(
    rf"(?:\bне\s+(?:используй|применяй|запускай|включай)\s+"
    rf"(?:(?:этот\s+)?плагин\s+)?{MOCT_NAME}\b|"
    rf"\b(?:do not|don't)\s+(?:use|run|invoke)\s+(?:the\s+)?(?:plugin\s+)?{MOCT_NAME}\b)", re.I)
MOCT_WITHOUT = re.compile(rf"\bбез\s+(?:плагина\s+)?{MOCT_NAME}\b", re.I)
MOCT_INLINE = re.compile(rf"\b(?:с помощью|при помощи|используя|через|using|with|via)\s+{MOCT_NAME}\b", re.I)
MOCT_DISCUSSION = re.compile(
    rf"^\s*(?:(?:как\s+(?:работает|устроен|установить|обновить|настроить)|"
    rf"что\s+(?:такое|умеет|делает)|how\s+(?:does|to use))\s+(?:плагин\s+)?{MOCT_NAME}"
    rf"|{MOCT_NAME}\s*[,;:]?\s*(?:как\s+(?:ты\s+)?работаешь|что\s+ты\s+умеешь))\s*[?.!]*\s*$", re.I)
MOCT_INFORMATION_QUESTION = re.compile(
    rf"^\s*(?:(?:объясни|расскажи|explain)[,\s]+)?"
    rf"(?:как|что|почему|зачем|где|когда|какие|какой|какая|можно ли|умеет ли|"
    rf"how|what|why|which|where|can|does)\b[^.!?\n]*{MOCT_NAME}[^.!?\n]*[?.!]*\s*$", re.I)
MOCT_DEVELOPMENT = re.compile(
    rf"\b(?:улучши|доработай|исправь|обнови|установи|переименуй|настрой|отключи|"
    rf"improve|fix|update|install|rename|configure)\s+(?:сам\s+|плагин\s+|plugin\s+)?"
    rf"{MOCT_NAME}\b", re.I)
EXECUTE_PROMPT = re.compile(
    r"\b(?:и\s+)?(?:сразу\s+|затем\s+|потом\s+|после\s+этого\s+)?"
    r"(?:реализуй|выполни|исполни|воплоти|implement|execute|run)\b", re.I)
MODEL_APPROVAL = {"moct: разрешаю текущую модель", "moct: use current model"}
SPAWN_TOOL = re.compile(r"(?:.*[/.:_])?(?:Agent|spawn_agent)\Z")
READ_ONLY = re.compile(
    r"(?:ничего\s+не\s+(?:записывай|сохраняй|меняй|изменяй)|"
    r"не\s+(?:записывай|сохраняй|меняй|изменяй)(?:\s+файлы)?|"
    r"без\s+(?:записи|изменений)|только\s+(?:чтение|читай|прочитай)|"
    r"read.only|do\s+not\s+(?:write|modify)|don't\s+(?:write|modify))", re.I)
OVERRIDE = re.compile(
    r"\b(?:продолжай|продолжи|реализуй|выполни|выполняй|continue|proceed|implement)\s+"
    r"(?:пожалуйста[,\s]+)?(?:в|на|in|on)\s+(?:текущей\s+модели|этой\s+модели|"
    r"выбранной\s+модели|той\s+же\s+модели|дорогой\s+модели|"
    r"(?:gpt[- ]?[\d.]+[- ]?)?astra|(?:the\s+)?current\s+model)\b", re.I)
MAX_PENDING_AGE = 7 * 24 * 60 * 60
ONLY_PROMPT = re.compile(rf"\b(?:только|лишь|исключительно)\s+(?:сам\s+)?(?:{SHORT_RU}\s+)?промп?т\b|"
                         rf"\b(?:только|лишь|исключительно)\s+{VERB}{MODIFIERS}\s+{NOUN}|"
                         rf"\b(?:prompt\s+only|only\s+(?:(?:a|the)\s+)?(?:{SHORT_EN}\s+)?prompt)\b", re.I)
# Scope size requests to the prompt itself. A five-word slogan still needs a full brief.
AMOUNT = r"(?:\d+(?:[ ,.–-]\d+)*|од(?:но|ну|ин|ной)|дв[ае]|три|пару|one|two|three)"
UNIT_RU = r"(?:слов\w*|знак\w*|символ\w*|токен\w*|строк\w*|строч\w*|абзац\w*|предложени\w*)"
UNIT_EN = r"(?:words?|characters?|chars?|tokens?|lines?|paragraphs?|sentences?)"
SIZE_RU = (r"(?:(?:объ[её]мом|длиной|умести|уложи)\s+)?"
           rf"(?:(?:до|в|на|из|ровно|максимум|не более|не больше|не длиннее)\s+)?{AMOUNT}\s*{UNIT_RU}")
SIZE_EN = rf"(?:(?:under|within|in|of|up to|at most|no more than|exactly)\s+)?{AMOUNT}[- ]{UNIT_EN}"
CUSTOM_LENGTH = re.compile(
    rf"\b{SHORT_RU}\s+{NOUN}|"
    rf"\b{NOUN}[\s,:—-]+(?:(?:должен быть|должен занимать|сделай|напиши)\s+)?(?:{SHORT_RU}|{SIZE_RU})\b|"
    rf"\b(?:{SHORT_EN}|{SIZE_EN})\s+prompt\b|"
    rf"\bprompt[\s,:—-]+(?:(?:should be|must be|should fit in)\s+)?(?:{SHORT_EN}|{SIZE_EN})\b|"
    rf"\b(?:ответь|пиши)\s+{SHORT_RU}\b|\b(?:keep (?:the prompt|it)|answer) (?:short|brief|concise|briefly)\b",
    re.I)
SWITCH = re.compile(r"переключ|смен(?:и|ить|ите|ите)|выбер(?:и|ите)|выбрать|switch|choose|select", re.I)
CONTINUE_WORD = re.compile(r"продолж|реализуй|continue|proceed", re.I)
EXTERNAL_CHAT = re.compile(r"нов(?:ый|ом)\s+чат|друго(?:й|м)\s+(?:чат|сервис)|"
                           r"откро(?:й|йте|ешь)|open\b|new\s+chat", re.I)
TRANSFER = re.compile(r"встав|скопир|перенес|передай|передайте|\bpaste\b|\bcopy\b", re.I)
EXECUTOR_OPENING = re.compile(r"^(?:ты|вы|твоя задача|ваша задача|создай|напиши|составь|сделай|разработай|"
                              r"you are|your task|create|write|build|design|draft)\b", re.I)


def markdown_parts(message):
    """Separate unquoted prose and complete top-level fenced blocks."""
    prose = []
    blocks = []
    fence = None
    body = []
    for line in message.splitlines():
        stripped = line.lstrip()
        if fence is not None:
            closing = stripped.rstrip()
            if len(closing) >= len(fence) and closing == fence[0] * len(closing):
                blocks.append("\n".join(body))
                fence = None
                body = []
            else:
                body.append(line)
            continue
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if marker:
            fence = marker.group(0)
        elif not stripped.startswith(">"):
            prose.append(line)
    return "\n".join(prose), blocks


def has_handoff(advice):
    """Only the author's own prose can tell the user what to do next."""
    return bool((SWITCH.search(advice) and CONTINUE_WORD.search(advice)) or
                OVERRIDE.search(advice) or
                (EXTERNAL_CHAT.search(advice) and TRANSFER.search(advice)))


def request_text(prompt):
    """Ignore quoted examples and code; never promote their contents to context."""
    prompt = unicodedata.normalize("NFKC", html.unescape(prompt))
    text, _ = markdown_parts(prompt)
    for pattern in (r"`+[^`\n]*`+", r"«[^»]*»", r'“[^”]*”', r'"[^"\n]*"', r"'[^'\n]*'"):
        text = re.sub(pattern, " ", text)
    return text


def is_prompt_request(prompt):
    if not isinstance(prompt, str) or not prompt.strip():
        return False
    text = MOCT_MARKDOWN.sub("@moct", request_text(prompt))
    without_moct = MOCT_INLINE.sub(" ", MOCT_PREFIX.sub("", text.lstrip(), count=1))
    return bool(EXPLICIT.search(text) or any(
        pattern.search(candidate)
        for candidate in (text, without_moct)
        for pattern in (RU_REQUEST, RU_NEED, EN_REQUEST)))


def is_continuation(prompt):
    return bool(isinstance(prompt, str) and CONTINUE.search(request_text(prompt)))


def is_auto_request(prompt):
    if not isinstance(prompt, str):
        return False
    lines = prompt.strip().splitlines()
    if lines and lines[0].strip().casefold() in MODEL_APPROVAL:
        lines = lines[1:]
    if not lines:
        return False
    body = "\n".join(lines)
    text = MOCT_MARKDOWN.sub("@moct", request_text(body)).strip()
    if not text or ONLY_PROMPT.search(text) or MOCT_OPT_OUT.search(text):
        return False
    without_opted_out = MOCT_WITHOUT.sub(" ", text)
    if not (LATIN_MOCT.search(without_opted_out) or RUSSIAN_MOCT.search(without_opted_out)):
        return False
    without_moct = MOCT_INLINE.sub(" ", MOCT_PREFIX.sub("", text, count=1))
    prompt_request = any(pattern.search(candidate)
                         for candidate in (text, without_moct)
                         for pattern in (RU_REQUEST, RU_NEED, EN_REQUEST))
    if prompt_request and not EXECUTE_PROMPT.search(text):
        return False
    if AUTO_COMMAND.fullmatch(lines[0].strip()):
        return True
    if (MOCT_DISCUSSION.fullmatch(text) or MOCT_INFORMATION_QUESTION.fullmatch(text)
            or MOCT_DEVELOPMENT.search(text)):
        return False
    return True


def model_preference(data_dir, model, *, coordinator=False):
    if not data_dir:
        return "open"
    file = Path(data_dir) / "confirm-models.txt"
    try:
        if not stat.S_ISREG(file.lstat().st_mode):
            return "confirm"
        with file.open(encoding="utf-8") as stream:
            raw = stream.read(4097)
    except (FileNotFoundError, NotADirectoryError):
        return "open"
    except (OSError, UnicodeError):
        return "confirm"
    if len(raw) > 4096:
        return "confirm"
    roles = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        rule = re.fullmatch(r"(after-sol |supervisor )?([a-zA-Z0-9*/._-]{1,100})", line.strip())
        if not rule or model == "unknown":
            return "confirm"
        if fnmatchcase(model, rule[2]):
            if not rule[1] or not runtime_checks.model_family(model, "astra"):
                return "confirm"
            roles.add(rule[1].strip())
    if not roles or (coordinator and "supervisor" in roles):
        return "open"
    return "after-sol" if "after-sol" in roles else "confirm"


def is_supervisor(model):
    return any(runtime_checks.model_family(model, family) for family in ("astra", "sol"))


def needs_model_confirmation(data_dir, model, *, coordinator=False):
    return model_preference(data_dir, model, coordinator=coordinator) != "open"


def read_only_request(prompt):
    for match in READ_ONLY.finditer(prompt):
        # Protecting a named fixture still permits a task-local change to another file.
        following = prompt[match.end():]
        named = re.match(r"\s+(?:(?:файл(?:ы)?|the\s+files?)\s+)?[`'\"«]?[\w./\\-]+\.[\w-]+", following, re.I)
        if not (named and not re.search(r"ничего|read.only|без\s+изменений", match[0], re.I)):
            return True
    return False


def _state_path(data_dir, session_id):
    if not data_dir or not isinstance(session_id, str) or not 1 <= len(session_id) <= 200:
        return None
    return Path(data_dir) / "handoffs" / (hashlib.sha256(session_id.encode("utf-8")).hexdigest() + ".json")


def _read_pending(path, now):
    if path is None:
        return None
    try:
        if path.is_symlink() or path.stat().st_size > 2048:
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(path, flags), encoding="utf-8") as stream:
            value = json.load(stream)
        model, created = value.get("author_model"), value.get("created_at")
        if (value.get("version") != 1 or not isinstance(model, str) or
                not MODEL_ID.fullmatch(model) or isinstance(created, bool) or
                not isinstance(created, (int, float)) or now - created > MAX_PENDING_AGE or
                created - now > 300):
            return None
        return value
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        return None


def _write_pending(path, model, now, only_prompt, default_depth, **stage):
    if path is None:
        return False
    temp_name = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if path.parent.is_symlink() or path.is_symlink():
            return False
        fd, temp_name = tempfile.mkstemp(prefix=".handoff-", dir=path.parent)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"version": 1, "author_model": model, "created_at": now,
                       "only_prompt": only_prompt, "default_depth": default_depth, **stage}, stream)
            stream.write("\n")
        os.replace(temp_name, path)
        return True
    except OSError:
        return False
    finally:
        if temp_name and os.path.exists(temp_name):
            try:
                os.unlink(temp_name)
            except OSError:
                pass


def _clear_pending(path):
    if path is not None:
        for marker in (path, path.with_suffix(".reviewed")):
            try:
                marker.unlink(missing_ok=True)
            except OSError:
                pass


def review_answer(pending, message, resumed=False):
    final = message.strip()
    # A clarification or an exact JSON response keeps its original format.
    if final.startswith(("{", "[")):
        try:
            if isinstance(json.loads(final), (dict, list)):
                return {}
        except (ValueError, RecursionError):
            pass
    prose, blocks = markdown_parts(final)
    handoff = has_handoff(prose)
    only_prompt = pending.get("only_prompt")
    if not blocks and not handoff and len(final) < 300 and final.endswith("?"):
        return {}
    if not (resumed or blocks or only_prompt or handoff or EXECUTOR_OPENING.match(prose)
            or re.search(r"промп?т|\bprompt\b", prose, re.I)):
        return {}

    corrections = []
    if pending.get("default_depth"):
        # Prompt-only replies can be plain text. In normal replies, exclude all commentary.
        body = blocks[0] if len(blocks) == 1 else ""
        if only_prompt and not blocks:
            body = prose
        size = len("".join(body.split()))
        if size < MIN_PROMPT_CHARS:
            corrections.append(
                f"В одном полном блоке задания найдено {size} знаков без пробелов. "
                f"Раскрой его до {MIN_PROMPT_CHARS} или более, ориентир 8 000–12 000. "
                "Разверни замысел, шаги, предметные примеры и проверяемые результаты. "
                "Сохрани объём, если пользователь явно задал его для самого промпта.")
    if not only_prompt and not handoff:
        corrections.append("Назови самого дешёвого пригодного исполнителя по доступным тарифам или обозначь неизвестную цену и попроси переключить весь чат "
                           "и написать «продолжай», либо укажи, куда вставить блок в новом чате.")
    if not corrections:
        return {}
    if only_prompt:
        corrections.append("Пользователь просил только блок промпта.")
    return {"decision": "block", "reason": (
        "moct: если задание готово, выдай его полностью в финальном ответе. "
        + " ".join(corrections) + " Если полный промпт уже появился выше, повтори его здесь целиком. "
        "Остановись до реализации. Если нужны исходные данные, "
        "задай один уточняющий вопрос. Это единственная проверка.")}


def stage_status(message):
    # The receipt is visible prose at the end of the answer, never part of a quoted brief.
    last_line = message.rstrip().rsplit("\n", 1)[-1].strip()
    prose, _ = markdown_parts(message)
    if not prose.strip() or prose.rstrip().rsplit("\n", 1)[-1].strip() != last_line:
        return None
    if last_line in ("moct: done", "moct: blocked", "moct: next manual"):
        return last_line.removeprefix("moct: ")
    prefix = "moct: next "
    if last_line.startswith(prefix) and MODEL_ID.fullmatch(last_line[len(prefix):]):
        return last_line


def guard_auto_spawn(payload, data_dir, pending):
    turn_id = payload.get("turn_id")
    tool = payload.get("tool_name")
    if (not pending or pending.get("phase") != "auto" or not turn_id
            or turn_id != pending.get("turn_id") or not isinstance(tool, str)
            or not SPAWN_TOOL.fullmatch(tool)):
        return {}

    args = payload.get("tool_input")
    args = args if isinstance(args, dict) else {}
    model = args.get("model")
    if (not isinstance(model, str) or not MODEL_ID.fullmatch(model) or model == "unknown"
            or args.get("fork_turns") != "none" or args.get("agent_type")):
        reason = "moct: for an automatic stage, pass the exact available model and fork_turns=none without a custom agent type."
    elif model_preference(data_dir, model) == "confirm":
        reason = f"moct: модель {model} требует подтверждения. Выберите доступную незаблокированную модель или сообщите, для какого шага нужна эта модель."
    elif runtime_checks.model_family(model, "astra"):
        name = args.get("task_name")
        if isinstance(name, str) and name.startswith("astra_") and runtime_checks.claim_astra(payload, data_dir, name[6:]):
            return {}
        reason = ("moct: Astra needs a finished Sol worker on this stage and the same standalone acceptance "
                  "command failing in the coordinator both before Sol and after its completion. "
                  "Name the worker astra_<Sol task_name>. Only one Astra dispatch per failed stage.")
    else:
        return {}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def route(payload, data_dir=None, now=None):
    if not isinstance(payload, dict):
        return {}
    event = payload.get("hook_event_name")
    state_dir = data_dir if data_dir is not None else os.environ.get("PLUGIN_DATA")
    path = _state_path(state_dir, payload.get("session_id"))
    stamp = time.time() if now is None else now
    pending = _read_pending(path, stamp)
    if event == "PreToolUse":
        return guard_auto_spawn(payload, state_dir, pending)
    if event == "Stop":
        message = payload.get("last_assistant_message")
        reviewed = False
        if pending is None and path is not None:
            pending = _read_pending(path.with_suffix(".reviewed"), stamp)
            reviewed = True
        if not pending or not isinstance(message, str) or not message.strip():
            return {}
        phase = pending.get("phase")
        status = stage_status(message)
        if phase in ("ready", "blocked", "auto"):
            return {}
        if phase == "running":
            if status == "done":
                _clear_pending(path)
            elif status:
                expected = status.removeprefix("moct: next ") if status.startswith("moct: next ") else None
                _write_pending(path, pending["author_model"], stamp, False, False,
                               phase="blocked" if status == "blocked" else "ready",
                               expected_model=expected)
            return {}
        if payload.get("stop_hook_active") and "default_depth" not in pending:
            return {}  # A pre-upgrade marker has no record of who requested a retry.
        correction = review_answer(pending, message, resumed=bool(payload.get("stop_hook_active")))
        if correction and not reviewed:
            # Atomically consume only moct's own retry; keep the marker for the next turn.
            try:
                os.replace(path, path.with_suffix(".reviewed"))
            except OSError:
                return {}
            return correction
        if (not correction and not pending.get("only_prompt") and status
                and (status.startswith("moct: next ") or status == "next manual")
                and has_handoff(markdown_parts(message)[0])):
            expected = status.removeprefix("moct: next ") if status.startswith("moct: next ") else None
            if _write_pending(path, pending["author_model"], stamp, False, False,
                              phase="ready", expected_model=expected):
                path.with_suffix(".reviewed").unlink(missing_ok=True)
        return {}
    if event != "UserPromptSubmit":
        return {}
    if pending is None and path is not None:
        pending = _read_pending(path.with_suffix(".reviewed"), stamp)
    prompt = payload.get("prompt")
    auto = is_auto_request(prompt)
    authoring = not auto and is_prompt_request(prompt)
    continuation = is_continuation(prompt)
    model = payload.get("model")
    active_model = model if isinstance(model, str) and MODEL_ID.fullmatch(model) else "unknown"
    can_write = payload.get("permission_mode") != "plan" and not (
        isinstance(prompt, str) and read_only_request(prompt))

    approved = False
    manual_handoff = continuation and pending and pending.get("phase") != "auto"
    if (auto or authoring or manual_handoff) and needs_model_confirmation(state_dir, active_model, coordinator=True):
        first_line = prompt.strip().splitlines()[0].strip().casefold()
        approved = first_line in MODEL_APPROVAL
        direct_continue = not (authoring or auto) and first_line.rstrip(".!") in (
            "продолжай в текущей модели", "continue in the current model")
        if not (approved or direct_continue):
            return {"decision": "block", "reason": (
                f"moct: для модели {active_model} требуется подтверждение по вашему списку расходов. "
                "Выберите бюджетную модель и повторите запрос. Для одного хода в текущей модели "
                "повторите запрос, добавив отдельную первую строку «moct: разрешаю текущую модель». "
                "For a one-turn override, start with the line ‘moct: use current model’.")}

    if auto:
        turn_id = payload.get("turn_id")
        recorded = False
        if can_write:
            _clear_pending(path)
            if isinstance(turn_id, str) and 1 <= len(turn_id) <= 200:
                recorded = _write_pending(path, active_model, stamp, False, False,
                                          phase="auto", turn_id=turn_id)
        context = (
            f"moct: selected automatic execution. Coordinator: {active_model}. "
            f"Guard recorded: {'yes' if recorded else 'no'}. "
            "Default to a direct pass. For a bounded input, read only the named source, "
            "produce all requested artifacts and verify them in one batched tool call when feasible. "
            "A second output format, a local check or a routing note does not need another model. "
            "Skip orchestration references, catalog probes and planner calls on this path. "
            "Use Sol for the unresolved stage. Wait for worker completion, including after an interim message. "
            f'Before dispatching any Astra, run python3 -B "{SKILL.parents[2] / "scripts/astra_gate.py"}" SOL_TASK_NAME ASTRA_MODEL_ID. '
            "Proceed only on its ALLOW for this stage. "
            "If a separate worker is explicitly requested or needed for a distinct capability, "
            f"follow {SKILL.parent / 'references/automatic.md'} only with Guard recorded: yes. "
            "Otherwise use a manual handoff when delegation is needed."
        )
        if is_supervisor(active_model):
            context = (
                f"moct: selected automatic execution. Coordinator: {active_model}. "
                f"Guard recorded: {'yes' if recorded else 'no'}. "
                "Assess required quality before choosing executors. Split only where requirements differ; "
                "an indivisible task is one whole stage. Assign each stage to the least expensive available "
                "model able to meet its criteria, including a single small task. If a cheaper model fits, "
                "dispatch it with explicit model and fork_turns=none. Keep execution here only if this chat "
                "is the cheapest fit or the user requests it. Skip an unsuitable tier upfront. "
                "Use the host catalog, group adjacent work, send only inputs and checks, verify the result, "
                "and promote only a failed stage. Use objective checks or review against the brief. "
                "If delegation is unavailable or a necessary model is protected, report the handoff. "
                "Guard recorded: yes is required for dispatch. Honor the existing protected Astra fallback."
            )
        return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}

    if pending and pending.get("phase") == "auto":
        if can_write and pending.get("turn_id") != payload.get("turn_id"):
            _clear_pending(path)
        pending = None

    guard_recorded = False
    if authoring and can_write:
        text = request_text(prompt)
        guard_recorded = _write_pending(path, active_model, stamp,
                                        bool(ONLY_PROMPT.search(text)), not CUSTOM_LENGTH.search(text))
    elif continuation and pending:
        override = approved or bool(OVERRIDE.search(request_text(prompt)))
        phase = pending.get("phase")
        expected = pending.get("expected_model")
        if phase:
            if (not override and phase == "ready" and isinstance(expected, str)
                    and MODEL_ID.fullmatch(expected) and active_model != expected):
                return {"decision": "block", "reason": (
                    f"moct: для следующего этапа рекомендована модель {expected}. "
                    "Выберите её и напишите «продолжай». Если вы сознательно выбрали другую, "
                    "напишите «продолжай в текущей модели».")}
            if can_write:
                guard_recorded = _write_pending(path, active_model, stamp, False, False, phase="running")
            context = (
                f"moct: Read {SKILL} and the staged execution instructions in references/moct.md. "
                f"Current Codex model: {active_model}. Stage tracking: {'active' if guard_recorded else 'unavailable'}. "
                "Recover the plan and latest verified checkpoint. Run only the authorized stage, "
                "verify it, recommend the cheapest capable model for the next stage and stop. "
                "Finish with its moct status line; report missing prerequisites or completion as appropriate. "
                "Respect the user's latest instructions and output format."
            )
            return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}
        if not override and (active_model == "unknown" or pending["author_model"] == "unknown"):
            return {"decision": "block", "reason": (
                "moct: не удалось проверить модель чата. Переключите чат на "
                "рекомендованную модель и напишите «продолжай в выбранной модели». "
                "Это подтверждение применится только к текущей передаче.")}
        if not override and active_model == pending["author_model"]:
            return {"decision": "block", "reason": (
                "moct: по-прежнему выбрана модель, создававшая промпт. "
                "Переключите модель всего чата на рекомендованного исполнителя и напишите "
                "«продолжай». Если вы намеренно хотите выполнить работу в той же модели, "
                "напишите «продолжай в текущей модели».")}
        if can_write:
            _clear_pending(path)
    elif not authoring and not continuation:
        if pending and can_write and not pending.get("phase"):
            _clear_pending(path)
        # A question between steps should preserve the handoff. If an ordinary turn
        # follows an unfinished execution, its final answer cannot change the route.
        elif can_write and pending and pending.get("phase") == "running":
            _write_pending(path, pending["author_model"], stamp, False, False, phase="blocked")
        return {}

    if not authoring:
        if path and not pending:
            return {}  # Ordinary continuation in a chat with no recorded handoff.
        context = (
            f"moct: Codex reported the active model as {active_model}. Check for an existing brief; "
            "after such a handoff, use it and the latest corrections. Honor the selected executor; "
            "do not silently keep executing on the author model."
        )
    else:
        context = (
            f"moct: Read {SKILL}. Codex reported the active model as {active_model}. "
            f"The handoff guard was {'recorded' if guard_recorded else 'not recorded for this turn'}. "
            "Confirm authoring intent. One author develops the concept and returns the full prompt "
            f"in one block (8000–12000 non-whitespace characters, minimum {MIN_PROMPT_CHARS}, unless "
            "the user set a size). Give the handoff advice unless prompt-only. Stop before execution. "
            "After a hook retry, restore the complete deliverable in the last answer."
        )
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context}}


def hook(payload, data_dir=None, now=None):
    result = route(payload, data_dir, now)
    if not isinstance(payload, dict) or result.get("decision") == "block":
        return result
    event = payload.get("hook_event_name")
    turn = payload.get("turn_id")
    if not isinstance(turn, str) or not turn:
        return result
    state_dir = data_dir if data_dir is not None else os.environ.get("PLUGIN_DATA")
    path = _state_path(state_dir, payload.get("session_id"))
    marker = path.with_suffix(".usage") if path else None
    stamp = time.time() if now is None else now
    if event == "UserPromptSubmit" and "additionalContext" in result.get("hookSpecificOutput", {}):
        prompt = payload.get("prompt") or ""
        language = "ru" if re.search("[А-Яа-яЁё]", prompt) else "en"
        inline = is_auto_request(prompt) and not runtime_checks.STRICT.search(prompt)
        supervisor = inline and is_supervisor(payload.get("model"))
        mode = "inline" if inline and not supervisor else "event"
        receipt = None
        if payload.get("permission_mode") != "plan" and not read_only_request(prompt):
            if _write_pending(marker, "moct", stamp, False, False, turn_id=turn, language=language, mode=mode):
                receipt = runtime_checks.receipt_file(state_dir, payload["session_id"], turn)
        output = result["hookSpecificOutput"]
        output["additionalContext"] += f" moct-report/{language}/{mode}."
        if supervisor:
            output["additionalContext"] += " The Stop hook reports final usage automatically."
            if receipt:
                output["additionalContext"] += " End with " + runtime_checks.receipt_link(receipt, language)
        elif inline:
            reporter = SKILL.parent / "scripts" / "inspect_run.py"
            output["additionalContext"] += (
                f' End the final response with the measured line from python3 -B "{reporter}" --footer --lang {language} '
                + (f'--receipt "{receipt}" ' if receipt else "") +
                "(Windows: py -3 -B). Batch it with the last acceptance check. Copy its output verbatim. "
                "The final receipt measures savings only after the whole turn closes.")
    elif event == "Stop":
        stored = _read_pending(marker, stamp)
        try:
            settings = ((stored["language"], stored["mode"]) if stored and stored.get("turn_id") == turn
                        else runtime_checks.read_marker(payload))
        except runtime_checks.LOG_ERRORS:
            settings = None
        if settings:
            receipt = (runtime_checks.receipt_file(state_dir, payload["session_id"], turn)
                       if stored and stored.get("turn_id") == turn else None)
            return runtime_checks.usage_at_stop(payload, settings[0], settings[1] == "inline", receipt)
    elif event == "PreToolUse" and not result:
        args = payload.get("tool_input")
        if SPAWN_TOOL.fullmatch(str(payload.get("tool_name", ""))) and isinstance(args, dict):
            saved = _read_pending(path, stamp)
            if not saved or saved.get("phase") != "auto" or saved.get("turn_id") != turn:
                parent = runtime_checks.parent_turn(payload)
                parent_state = _read_pending(_state_path(state_dir, parent[0]), stamp) if parent else None
                if parent_state and parent_state.get("phase") == "auto" and parent_state.get("turn_id") == parent[1]:
                    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                            "permissionDecisionReason": "moct: return the stage result to the coordinator for routing."}}
                if not runtime_checks.model_family(args.get("model"), "astra"):
                    return result
                try:
                    tracked = runtime_checks.read_marker(payload)
                except runtime_checks.LOG_ERRORS:
                    tracked = None
                if tracked:
                    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                            "permissionDecisionReason": "moct: no guarded automatic stage for this turn."}}
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            result = {}
        else:
            result = hook(json.loads(raw))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        result = {}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
