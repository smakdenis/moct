"""Verify an Astra stage before the coordinator asks Codex to start a paid worker."""
import argparse
import os
from pathlib import Path
import re
import sys
import time

sys.dont_write_bytecode = True
import prompt_trigger as trigger


def check(stage, model, session, data_dir):
    if not session or not re.fullmatch(r"[a-z0-9_]{1,60}", stage) or not trigger.MODEL_ID.fullmatch(model):
        return False
    if not trigger.runtime_checks.model_family(model, "astra") or trigger.model_preference(data_dir, model) == "confirm":
        return False
    pending = trigger._read_pending(trigger._state_path(data_dir, session), time.time())
    if not pending or pending.get("phase") != "auto" or not pending.get("turn_id"):
        return False
    payload = {"session_id": session, "turn_id": pending["turn_id"]}
    try:
        return trigger.runtime_checks.sol_failure(payload, stage, require_active=True)
    except trigger.runtime_checks.LOG_ERRORS:
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", help="completed Sol task name")
    parser.add_argument("model", help="available Astra model ID")
    args = parser.parse_args()
    directory = Path(os.environ.get("PLUGIN_DATA") or trigger.runtime_checks.local_database().parent / "plugins/data/moct-moct")
    if check(args.stage, args.model, os.environ.get("CODEX_THREAD_ID"), directory):
        print(f"moct ALLOW astra_{args.stage} {args.model}")
    else:
        sys.exit("moct DENY: no verified eligible Sol failure for this stage. If the check overlapped Sol, "
                 "wait for its completed turn, repeat the same standalone check once, and retry only on failure. "
                 "Respect a prior Astra dispatch or personal confirmation rule.")
