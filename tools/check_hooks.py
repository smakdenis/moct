"""Show moct's effective Codex hook trust for the current working directory."""
import json
from pathlib import Path
import subprocess
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from setup_moct import cli


def check(binary, cwd):
    proc = subprocess.Popen([binary, "app-server", "--stdio"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            text=True, encoding="utf-8")
    timeout = threading.Timer(20, proc.kill)
    timeout.start()
    try:
        def send(message):
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()

        def request(number, method, params):
            send({"id": number, "method": method, "params": params})
            for line in proc.stdout:
                value = json.loads(line)
                if value.get("id") == number:
                    if "error" in value:
                        raise ValueError(value["error"])
                    return value["result"]
            raise RuntimeError("Codex closed the connection or timed out")

        request(1, "initialize", {"clientInfo": {"name": "moct-check", "version": "1"},
                                  "capabilities": {"experimentalApi": True}})
        send({"method": "initialized", "params": {}})
        state = request(2, "hooks/list", {"cwds": [str(cwd)]})
        return [hook for entry in state["data"] for hook in entry["hooks"]
                if hook.get("pluginId") == "moct@moct"]
    finally:
        timeout.cancel()
        proc.kill()
        proc.communicate()


if __name__ == "__main__":
    try:
        binary = cli()
        if not binary:
            sys.exit("Install or open the Codex CLI to inspect its hook state.")
        hooks = check(binary, Path.cwd().resolve())
        for hook in hooks:
            print(hook["eventName"], hook["trustStatus"], "enabled" if hook["enabled"] else "disabled")
        expected = {"preToolUse", "userPromptSubmit", "stop"}
        if ({hook["eventName"] for hook in hooks} != expected or len(hooks) != 3 or
                any(not hook["enabled"] or hook["trustStatus"] != "trusted" for hook in hooks)):
            sys.exit("Open /hooks in Codex for this workspace and review the current moct handlers.")
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        sys.exit(f"moct hook check: {error}")
