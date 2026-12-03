"""Repository entry point for the comparison utility shipped with moct."""
from pathlib import Path
import runpy
import sys

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/moct/skills/moct/scripts"
sys.path.insert(0, str(SCRIPTS))
from paired_usage import compare

if __name__ == "__main__":
    runpy.run_path(str(SCRIPTS / "paired_usage.py"), run_name="__main__")
