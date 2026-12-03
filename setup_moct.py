#!/usr/bin/env python3
"""Interactive moct setup; the same installer runs on macOS and Windows."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote, urlencode

from install_skill import CLIENTS, install

ROOT = Path(__file__).resolve().parent
REPO = "https://github.com/smakdenis/moct.git"
MARKET = Path(".agents/plugins/marketplace.json")
MANIFEST = Path("plugins/moct/.codex-plugin/plugin.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def cli():
    path = shutil.which("codex")
    if path:
        return path
    for app in ("ChatGPT", "Codex"):
        for location in (Path("/Applications"), Path.home() / "Applications"):
            path = location / (app + ".app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex")
            if path.is_file() and os.access(path, os.X_OK):
                return str(path)
    return None


def version(value):
    parts = value.split(".")
    if len(parts) != 3 or not all(p.isascii() and p.isdigit() for p in parts):
        raise ValueError(f"Unrecognized release version {value!r}")
    return tuple(map(int, parts))


def local_link(root):
    path = (root / MARKET).resolve(strict=True)
    return "codex://plugins/moct?" + urlencode({"marketplacePath": str(path)}, quote_via=quote)


def desktop_install():
    link = local_link(ROOT)
    if os.name == "nt":
        os.startfile(link)
    else:
        subprocess.run(["open", link], check=True)
    print("In Codex, open moct and click Install. Check the version on the plugin card.")
    print("Keep this extracted folder for the local source. Download a new ZIP to update.")


def move_legacy(home, confirm):
    """Only retire the known single-plugin home catalog, with consent and a backup."""
    manifest = home / MARKET
    if not manifest.is_file():
        return None
    data = read(manifest)
    if data.get("name") != "moct":
        return None
    entries = data.get("plugins")
    known = (manifest.resolve() == home.resolve() / MARKET and isinstance(entries, list)
             and len(entries) == 1 and entries[0].get("name") == "moct"
             and entries[0].get("source") == {"source": "local", "path": "./.codex/plugins/moct"})
    if not known:
        raise ValueError(f"Another catalog is named moct. Review {manifest} before continuing.")
    if not confirm(f"Back up the old moct-only catalog at {manifest} and use GitHub?"):
        raise ValueError("Canceled. The old catalog is still active.")
    backup_dir = Path(tempfile.mkdtemp(prefix="moct-backup-", dir=manifest.parent))
    backup = backup_dir / manifest.name
    manifest.rename(backup)
    print(f"Previous catalog saved at {backup}")
    return backup


def git_install(run, home, expected, confirm):
    def markets():
        return [m for m in run("marketplace", "list")["marketplaces"] if m["name"] == "moct"]

    def official(row):
        source = row.get("marketplaceSource") or {}
        return (source.get("sourceType") == "git" and source.get("source", "").rstrip("/")
                in (REPO, REPO[:-4], "smakdenis/moct"))

    backup = None
    try:
        # Register and refresh before moving any existing single-plugin catalog.
        entries = markets()
        configured = [m for m in entries if m.get("marketplaceSource") and not official(m)]
        if configured:
            raise ValueError(f"A different configured moct source is active at {configured[0]['root']}. "
                             "Use the ZIP option or review that source in Codex.")
        if any(official(m) for m in entries):
            run("marketplace", "upgrade", "moct")
        else:
            run("marketplace", "add", REPO)
        entries = markets()
        git_rows = [m for m in entries if official(m)]
        if len(git_rows) != 1:
            raise ValueError("GitHub source was not registered. Use the extracted ZIP option.")
        git_version = read(Path(git_rows[0]["root"]) / MANIFEST)["version"]
        if version(git_version) < version(expected):
            raise ValueError(f"GitHub currently offers {git_version}. Use the extracted ZIP to install {expected}.")
        if any(not official(m) for m in entries):
            backup = move_legacy(home, confirm)
            entries = markets()
        if len(entries) != 1 or not official(entries[0]):
            raise ValueError("Two catalogs still resolve to moct. Review the sources in Codex.")
        run("add", "moct@moct")
        installed = run("list", "--marketplace", "moct")["installed"]
        if not any(row.get("pluginId") == "moct@moct" and row.get("enabled") is True
                   and row.get("installed") is True and row.get("version") == git_version
                   and official(row) for row in installed):
            raise ValueError("Codex did not confirm the requested version and GitHub source.")
        print(f"Verified moct {git_version} in Codex. Updates come from {REPO}.")
    except BaseException:
        original = home / MARKET
        if backup and backup.exists() and not original.exists():
            backup.rename(original)
            print("Previous home catalog restored.")
        raise


def yes(question):
    return input(question + " [y/N] ").strip().lower() in {"y", "yes"}


def install_client(target):
    try:
        return install(target)
    except FileExistsError:
        variable, default_folder = CLIENTS[target]
        root = Path(os.environ.get(variable) or Path.home() / default_folder).expanduser()
        dest = root / "skills" / "moct"
        if dest.is_symlink() or not dest.is_dir() or not (dest / "SKILL.md").is_file():
            raise
        if not yes(f"Move the existing {dest} folder, including any edits, to a backup and install moct?"):
            raise
        backup = Path(tempfile.mkdtemp(prefix="moct-backup-", dir=root)) / "moct"
        dest.rename(backup)
        print(f"Previous skill saved at {backup}")
        try:
            return install(target)
        except BaseException:
            if not dest.exists() and not dest.is_symlink():
                backup.rename(dest)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("codex", "deepseek", "kimi"))
    parser.add_argument("--desktop", action="store_true", help="Open the extracted marketplace directly in Codex")
    args = parser.parse_args()
    expected = read(ROOT / MANIFEST)["version"]
    target = args.target
    if not target:
        print(f"Install moct {expected}\n1. Codex (press Enter)\n2. DeepSeek Harness\n3. Kimi Code")
        target = {"": "codex", "1": "codex", "2": "deepseek", "3": "kimi"}.get(input("Choose: ").strip())
        if not target:
            raise ValueError("Choose 1, 2 or 3.")
    if target != "codex":
        path, status = install_client(target)
        print(f"{target}: {status} at {path}. Open a new session.")
        return
    binary = cli()
    has_git = shutil.which("git")
    if args.desktop or not (binary and has_git):
        desktop_install()
    else:
        # Start outside the downloaded repo so its own catalog cannot shadow GitHub.
        with tempfile.TemporaryDirectory(prefix="moct-setup-") as cwd:
            def run(*args):
                proc = subprocess.run([binary, "plugin", *args, "--json"], cwd=cwd,
                                      capture_output=True, encoding="utf-8", errors="replace")
                if proc.returncode:
                    raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "Codex CLI failed")
                return json.loads(proc.stdout)
            try:
                git_install(run, Path.home(), expected, yes)
            except (OSError, ValueError, RuntimeError) as error:
                print(f"GitHub installation did not finish: {error}")
                if not yes("Open the plugin from this extracted ZIP in Codex instead?"):
                    raise
                desktop_install()
    print("In Codex, review the three moct hooks when prompted. Start a new chat and type: "
          "moct, summarize these notes.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, EOFError, KeyError) as e:
        sys.exit(f"moct setup: {e}")
