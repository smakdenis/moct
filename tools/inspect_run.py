"""Run the Codex inspection utility packaged with the moct skill."""
from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    script = Path(__file__).resolve().parents[1] / "plugins/moct/skills/moct/scripts/inspect_run.py"
    sys.path.insert(0, str(script.parent))
    runpy.run_path(str(script), run_name="__main__")
