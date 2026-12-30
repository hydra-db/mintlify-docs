#!/usr/bin/env python3
"""Scan Git objects without printing credentials or reading unstaged files."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

# mintlify-docs managed secret check v1
MARKER = b"# mintlify-docs managed secret check v1"
RULES = {
    "HydraDB API key": rb"sk_(?:live|test)_[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{20,}",
    "AWS access key ID": rb"(?:AKIA|ASIA)[A-Z0-9]{16}",
    "GitHub token": rb"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{70,})",
    "Slack token": rb"xox[baprs]-[A-Za-z0-9-]{30,}",
    "Slack webhook": rb"hooks\.slack\.com/services/[A-Za-z0-9/]{35,}",
    "private key": rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
}


def git(*args):
    return subprocess.check_output(["git", *args])


def install():
    if subprocess.run(["git", "config", "--get", "core.hooksPath"],
                      stdout=subprocess.DEVNULL).returncode == 0:
        sys.exit("Custom core.hooksPath configured. Call .github/check_secrets.py from your hook.")
    hook = Path(os.fsdecode(git("rev-parse", "--git-path", "hooks/pre-commit").strip()))
    hook.parent.mkdir(parents=True, exist_ok=True)
    if hook.is_symlink() or (hook.exists() and MARKER not in hook.read_bytes().splitlines()):
        sys.exit("Existing pre-commit hook preserved. Add python3 .github/check_secrets.py to it.")
    hook.write_bytes(Path(__file__).read_bytes())
    hook.chmod(0o755)
    print("Installed the mintlify-docs pre-commit secret check.")


def read_blob(batch, oid):
    batch.stdin.write(oid + b"\n")
    batch.stdin.flush()
    header = batch.stdout.readline().split()
    if len(header) != 3 or header[:2] != [oid, b"blob"]:
        sys.exit("Could not read Git object. Secret scan incomplete.")
    data = batch.stdout.read(int(header[2]))
    if batch.stdout.read(1) != b"\n":
        sys.exit("Incomplete Git object. Secret scan incomplete.")
    return data


def scan(trees):
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as batch:
        scan_trees(trees, batch)


def scan_trees(trees, batch):
    seen = set()
    failed = False
    for tree in trees:
        for entry in git("ls-tree", "-rz", tree).split(b"\0"):
            if not entry:
                continue
            meta, path = entry.split(b"\t", 1)
            _, kind, oid = meta.split()
            if kind != b"blob":
                continue
            safe_path = path
            for pattern in RULES.values():
                safe_path = re.sub(pattern, b"[redacted]", safe_path)
            if safe_path != path:
                print(f"{tree[:12]}: credential in a filename (redacted)")
                failed = True
            # A renamed bytecode file can have an already-seen object ID.
            if path.lower().endswith((b".pyc", b".pyo")):
                print(f"{tree[:12]}: Python bytecode is forbidden: {os.fsdecode(safe_path)!r}")
                failed = True
            if oid in seen:
                continue
            seen.add(oid)
            data = read_blob(batch, oid)
            for name, pattern in RULES.items():
                match = re.search(pattern, data)
                if match:
                    line = data.count(b"\n", 0, match.start()) + 1
                    print(f"{tree[:12]}: {os.fsdecode(safe_path)!r}:{line}: {name}")
                    failed = True
    if failed:
        sys.exit("Remove credentials from every affected commit. Use GitHub Actions secrets.")


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true")
    mode.add_argument("--ci", action="store_true")
    args = parser.parse_args()
    if args.install:
        install()
    elif args.ci:
        base = os.environ.get("BASE_SHA", "")
        if not base or not base.strip("0"):
            base = "refs/remotes/origin/main"
        # Always check the final tree, even if a new branch points at main.
        commits = git("rev-list", "--reverse", "HEAD", "^" + base).decode().splitlines()
        scan(commits or ["HEAD"])
    else:
        scan([git("write-tree").decode().strip()])


if __name__ == "__main__":
    main()
